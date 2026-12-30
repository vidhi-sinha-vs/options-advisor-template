# Research — the single evidence root

**First principle: every strategy rule and constant is research-backed.** Nothing in
`FRAMEWORK.md` or `scripts/` is a free parameter — each traces to a cited finding that
has survived (or been explicitly weakened by) adversarial review. This is the **one
research document**: the corpus, the method, every verified claim with its vote tally,
the constant→evidence provenance map, the open research debt, and the consolidated
source list. The derivation chain is:

```
RESEARCH.md (this file)  ──distilled into──▶  FRAMEWORK.md  ──implemented by──▶  scripts/*.py  ──pinned by──▶  tests/*.py
```

Read this with `UPDATING.md` §3 (the code-side map: rule → constant → test). When you
add or change a strategy constant, you must be able to point at a claim row in §4/§5
below. If you can't, it isn't ready — it's a hypothesis, and it goes through the §2
method first (`EVOLUTION.md` governs whether it even becomes a build unit).

> **History.** This file consolidates what were five fragmented docs
> (`deep-research-report.md`, `CLAIMS-AUDIT.md` + `-FINDINGS`, `RESEARCH-AGENDA.md` +
> `-FINDINGS`, `IV-RANK-GATE-FINDINGS.md`) into one. The only research doc kept
> separate is `cowork-deep-research.md` — it is about *building in Cowork*, not options
> strategy, and other docs depend on it. Per-claim verbose reasoning lives in git
> history; this file keeps the load-bearing verdict, evidence, revised constant, and
> any conflict-to-surface.

---

## 1. The corpus (root → derived)

| Source | Role | Method | Feeds |
|---|---|---|---|
| v1 synthesis (§7 here) | Root evidence base + citations | broad synthesis (NOT itself 3-vote; its load-bearing claims were retro-audited as CL-1..13) | original `FRAMEWORK.md` |
| Foundational-gate audit (§4a) | 2 gates that v1 asserted but never tested | 3-vote, six-axis (2026-06-24) | FRAMEWORK §1 gates 1 & 3 |
| Claims audit (§4b) | 13 load-bearing claims CL-1..CL-13 | 3-vote, six-axis (2026-06-23) | FRAMEWORK **v2** recalibration |
| G-011 gate metric (§4c) | IVP-vs-IVR / threshold / application | 16-agent (4 finders × 3-lens) (2026-06-23) | FRAMEWORK **v2.1** §1.4 |
| New-module math (§4d) | optmath + portfolio aggregation | 3-vote, 3-lens re-verify of corrected values (2026-06-24) | BACKLOG G-012 / G-013 |
| Topic-4 rework — CSP gate & scorecard (§4e) | EV formula, richness band, thresholds | 102-agent deep-research fan-out (2026-07-03) | CSP build lane eligible |
| Topic-5 rework — LEAP & PMCC management (§4f) | roll / assignment / dividend rules | 103-agent deep-research fan-out (2026-07-03) | manage-position build lane eligible |
| Screener ranking signal (§4g) | ordering signal + adverse selection | 103-agent deep-research fan-out (2026-07-06) | B-001 / FRAMEWORK §7 |
| Held-longs momentum trigger (§4h) | defensive conversation trigger | deep-research fan-out (2026-07-06) | FW-5.5 / 5.6 (B-002) |
| Asia-semis early warning (§4i) | honest negative — signal refuted | deep-research fan-out (2026-07-06) | G-023 retired |
| LEAP-entry lens (§4j) | buy-side IVP & entry criteria | deep-research fan-out (2026-07-06) | FW-7.7 (B-002) |

**Scope note:** this file is the *strategy* evidence root. Market/thesis
deep-research runs (landscapes, investment theses, name deep-dives) land their
full reports in the repo-root `research/` dir instead (directing-research skill
§7) — never add them here, and never leave them only in a memory body.

The not-yet-incorporated research (5 topics that returned NEEDS-REWORK and need
formula-level rework before they can even be re-verified) is **open debt**, tracked in
§6 — not live evidence.

---

## 2. The adversarial 3-vote method (how a claim earns its place)

The system does not trust a single pass — not its own, not a model's. Every
load-bearing claim is attacked by **three skeptics, each told to refute and each
grounded by its own independent web search**. This is the standard method for
every claim in §4 and for any future research change.

**Corrected 2026-07-29 (audit F-A15).** This paragraph used to say "three
independent skeptics, each viewing the claim through a **different lens**". The
lens sets below are real, but they were applied in the MANUAL passes (§4a-§4d).
The automated harness (`.claude/workflows/deep-research.js`) issues the
**identical prompt** to all three voters on **one model tier**, differing only by
a printed voter index — so §4e-§4j's ~150 claims are 3-vote, not 3-lens. What
makes those votes non-redundant is the per-voter independent `WebSearch`, and it
measurably works: **35% of tallies are split** (29x 2-1, 18x 1-2), which
identical samplers would not produce. What is still missing is **calibration** —
there is no human-label set, so a vote tally is a heuristic grade and never a
measured probability. `research/2026-06-27-llm-research-execution-guardrails.md`
says so directly: "Calibration is the biggest open hole."

**The house rule.** A claim's prior verdict is **overturned when ≥2 of 3 votes
disagree** — the majority verdict is then *adopted* (and flagged "SHIFTED"). One dissent
is noted but does not flip the verdict.

**The lenses (pick the set that fits the claim).**
- *Six-axis (gates, claims audit):* mechanism · evidence-against · boundary conditions ·
  era sensitivity · single-stock transfer · magnitude-after-costs-and-taxes.
- *3-lens (agenda / gate-metric / module math):* (A) formula/numerical-method or
  evidence quality · (B) single-stock-semis transfer / test-vector reproducibility ·
  (C) after-cost-and-tax magnitude / threshold support.

**Verdict vocabulary:** `HOLDS` · `HOLDS-WITH-CAVEATS` (HOLDS-WC) · `WEAKENED` ·
`REFUTED`, each with a confidence (low/med/high) and the vote tally (e.g. "WEAKENED,
0/3, high"). A WEAKENED/REFUTED verdict that is still encoded by a passing test is a
**conflict to surface** — it must get a RED test before the constant changes
(`UPDATING.md` §2).

**Why three, and why "refute."** Independent skeptics catch failure modes a single
confirmatory pass rationalizes away; forcing each to *refute* (default to refuted if the
evidence is index-only, heuristic-not-backtested, or evaporates after costs) biases
toward honesty over confirmation. The recurring finding across every corpus — **the
strong evidence is index-level and does not transfer cleanly to single-name semis** — is
exactly what this framing surfaces.

**Multi-agent implementation.** For non-trivial questions the method runs as a
deterministic workflow: **finders** (one per sub-question, web-researched) → **3
adversarial verifiers per finding** (identically prompted, each prompted to refute
and each grounded by its own independent web search — NOT distinct lenses; the
lens sets above describe the manual §4a-§4d passes) →
**synthesis** that adopts any majority-refuted verdict. Per the project's deep-research
tiering, run finders/verifiers on cheaper models and synthesis (and any formula/test-
vector-recompute lens) on the strongest available. The G-011 pass (§4c, 16 agents) and
the foundational-gate + module-math passes (§4a/§4d) are the worked examples.

**Reusable adversarial prompt wrapper** (paste around any claim under test):

> *"Act as a skeptical quant reviewer trying to disprove this claim, not confirm it. Find:
> the strongest evidence AGAINST it; the conditions under which it fails; its sensitivity
> to sample era and to single-stock (vs index) application on liquid large-cap tech,
> semis-heavy; and whether the effect survives realistic costs and taxes. Conclude with a
> verdict (holds / holds-with-caveats / weakened / refuted), any revised threshold or
> constant, a worked test vector if a number changes, and citations. Prefer peer-reviewed
> or exchange/index-provider evidence; flag where the evidence is thin or index-only."*

---

## 3. Honest evidence posture (carried into every recommendation)

The single most replicated finding across the entire corpus: **the rigorous quantitative
evidence is index-based** (Cboe BXM/BXY/BXMD/PUT, SPX VRP, S&P DJI, AQR, ORATS
cross-sector) and **does not transfer cleanly** to single-name semiconductors, which carry
2–3× gap risk, binary scheduled-earnings events, tight intra-sector correlation, and (for dividend payers)
dividend early-assignment risk. The index variance-risk premium is a *correlation-risk*
premium from institutional index hedging; at the single-stock level it is "often zero or
even positive" (Carr & Wu 2009) — a **category difference, not a magnitude gradient** (CL-5,
REFUTED). The VRP edge is also weaker post-2010 across the board (Chicago Fed 2025).

So: no constant is transferred from the index benchmarks; where the engine states a
single-stock-semis threshold it is **evidence-based synthesis to be validated against the
user's own fills — not a backtested guarantee.** The advisor says so in its advice;
`FRAMEWORK.md` §honesty says so; this file says so here.

---

## 4. Verified claims

Every claim below has a vote tally. "Conflict" = the revised verdict is still encoded by a
passing test/live constant and needs a RED test before the constant moves (consolidated in
§5b).

### 4a. Foundational gates (3-vote, six-axis, 2026-06-24)

These two gates were asserted by the v1 synthesis and carried `HOLDS / confidence "—"`
for the system's whole life **without ever being adversarially tested** — the only
load-bearing rules in that state. Both were put through the 3-vote method; both survived
(0/3 refuted), but neither earns a bare HOLDS.

**GATE-1 — own-the-business 6–18mo gate.** `HOLDS-WC · 0/3 refuted · conf LOW` (lenses:
mechanism HOLDS-WC, boundary WEAKENED, magnitude WEAKENED).
- Necessary and non-redundant **for covered calls**: it is the only gate enforcing forward
  conviction; gate 6 (`assignment_acceptable`) is strictly weaker (a trader can accept
  assignment while intending to flip immediately — the §6 anti-pattern).
- The "6–18 month" horizon is an **uncalibrated practitioner default**, not a backtested
  threshold; for single-name semis the cyclical recovery horizon argues 18–36mo. Treat 6–18
  as a soft default.
- **For CSPs it is a category error**: a CSP obligates *purchase*, not 6–18mo holding — the
  operative test ("would you accept buying 100 shares at the strike?") is already carried by
  `assignment_acceptable`. → **deferred to CL-14** (a behavior change, RED-test-first; not
  done in the consolidation pass).
- **Correction recorded:** verdict HOLDS → HOLDS-WC; confidence "—" → LOW. Kept as a hard
  reject for covered calls.

**GATE-2 — liquidity gate.** `HOLDS-WC · 0/3 refuted · conf HIGH` (lenses: mechanism
HOLDS-WC, boundary WEAKENED, magnitude WEAKENED).
- The *principle* (reject chains you can't enter/exit near the mid) holds at high confidence.
- The *operationalization* (`OI≥100`, `vol≥10`) is a **data-quality proxy, not a strategy
  claim** — it sits 20–2000× below realistic near-ATM OI on the mega-cap semis, so it never
  binds as a liquidity discriminator for the target universe; it only catches Polygon
  zero-OI/zero-volume data artifacts. A true spread-width check is unavailable on the
  Polygon plan (`last_quote=null`).
- **Correction applied this pass:** sell-zone delta band `_SELL_ZONE_DELTA (0.15,0.45) →
  (0.10,0.37)` — the old band skipped the strong-uptrend write range (0.10–0.15, FRAMEWORK
  §2) and included the near-ATM anti-pattern region (0.37–0.45, FRAMEWORK §6). RED test first
  (`test_marketdata.py`: `..._covers_strong_uptrend_low_delta_write`,
  `..._excludes_near_atm_anti_pattern_strike`). Do **not** raise the OI/vol floors — without
  spread data a higher floor still never binds; keep them as data-integrity floors and treat
  the gate as a universe-selection check, not a per-strike discriminator.

### 4b. Strategy claims CL-1..CL-13 (3-vote, six-axis, 2026-06-23 — drove FRAMEWORK v2)

| ID | Claim (abbrev.) | Final verdict | Votes | Revised constant / action |
|---|---|---|---|---|
| **CL-1** (P0) | OTM ~30Δ beats full ATM on return/drawdown, preserves upside | **WEAKENED** (shifted) | 0/3 high | Strong-uptrend δ ceiling **no-write default** or ≤0.10–0.15 partial (not 0.20); direction (don't write ATM, don't cap winners) survives, magnitude doesn't |
| **CL-2** (P0) | Regime Δ bands 0.10–0.20 / 0.20–0.30 / 0.25–0.35 | **WEAKENED** (shifted) | 0/3 high | Widen ±0.05 → healthy (0.18,0.32), sideways (0.22,0.37); add overlap tie-breaker; bands were practitioner heuristics, never derived |
| **CL-3** (P0) | Avoid trades w/ earnings/major event within ~15d | **HOLDS-WC** | 2/3 med | Narrow **peer** window to 5–7d; reframe gate as "short option's expiry spans the earnings date" |
| **CL-4** (P0) | VRP edge weaker last ~15yr → be selective, not mechanical | **WEAKENED** (shifted) | 1/3 | Gate overwriting to IV-rank ≥35 (≥45 semis); ~40% single-stock VRP haircut as a floor, not a precise constant |
| **CL-5** (P0) | Index evidence (BXM/BXY/BXMD, AQR) transfers to single-stock tech | **REFUTED** (shifted) | 0/3 high | **No transferred constant.** Category difference (Carr & Wu); require per-ticker/regime validation. Systemic warrant for the whole framework |
| **CL-6** (P1) | 30–45 DTE preferable to weeklies | **WEAKENED** (shifted) | 0/3 high | `dte_target=30`, `dte_min=21`, `dte_max=45`; drop 45 as "co-equal optimum" (commissions collapsed; slippage now name-conditional; only gamma-risk arg remains) |
| **CL-7** (P1) | IV conditioning: low→light/no write; high→wider/smaller/partial | **WEAKENED** (shifted) | 1/3 | High-IV → **wider strike only**; remove `partial_only`/`size` clamp (VRP argues *more* notional at high IV); move size-cut to the earnings gate. Low-IV→light/no-write survives |
| **CL-8** (P1) | Manage before high-gamma stretch (~21 DTE) | **WEAKENED** (shifted) | 0/3 high | Range **21–35 DTE**, IV/earnings-conditioned; "before the earnings print" override; drop the "15–20% benefit" *profit-timing* magnitude (didn't replicate). **What survives:** DTE as a **gamma/assignment-risk modulator** (not a mechanical exit) for ITM/ATM shorts — the one rationale left after the audit (cf. CL-6 "only gamma-risk arg remains"). Primary triggers stay event + moneyness; DTE modulates their urgency. §5, doc-only/untested |
| **CL-9** (P1) | Size semis/hardware smaller than software/cloud | **WEAKENED** (shifted) | 1/3 | **Per-name realized-vol scaling**, not a sector binary (the binary *inverts* in 2026: two large-cap semis' HV30 > the sector's flagship name; two software/cloud names > it too). HV30 > 1.5× portfolio-median → partial/smaller lot |
| **CL-10** (P1) | Sideways = best; downtrend → reject as income trade | **WEAKENED** (shifted) | 1/3 | Sideways=best holds. Downtrend → **decline-speed gate**: REJECT if 20-day return < −10%; partial-only ≤40% on slow declines with positive VRP |
| **CL-11** (P2) | CC = long equity + short vol + often-uncompensated reversal (AQR) | **HOLDS-WC** | 2/3 | Label retained, precision reduced: smaller for OTM, uncertain for single-name. §6 framing caveat, not a calibrated drag |
| **CL-12** (P2) | PMCC: LEAP 0.70–0.85Δ / 365–540 DTE; short 0.20–0.30Δ | **HOLDS-WC** | 2/3 | Raise LEAP floor to **0.80–0.85** (semis gap risk); truncate DTE to **365–450**; short 0.20–0.30 (0.15–0.25 near earnings). When promoted to a constant, floor enters at 0.80 |
| **CL-13** (P2) | Live `iv_regime` (IV−RV proxy) ≈ IV rank, treat as directional | **WEAKENED** (2/3 dissent adopted) | 1/3 | Directional only under 4 gates: earnings/peer (15d/5–7d), matched HV lookback, spike suppression (IV>1.5× trailing-60d → fall back to IVP), spread ≥3–5 vol-pts. The ≥3vp floor shipped in v2 |

### 4c. G-011 — free IV-percentile selectivity signal (16-agent, 4 finders × 3-lens, 2026-06-23 → FRAMEWORK v2.1 §1.4)

All four sub-questions were refuted ≥2/3 on lens B (single-stock transfer) and/or C
(after-cost) — which *dictated* the design posture: the metric choice is robust, every
threshold is index-derived synthesis. **Confidence: LOW; advisory + memory-tunable; never
rejects a trade.**

- **Q1 metric:** IV **Percentile** primary (distributional, spike-robust); IV **Rank** only
  as a `>30pt` divergence/spike alarm (IVR is range-based → one post-earnings spike depresses
  it for ~12 months; chronic on semis' 4 earnings/yr). Refuted 2/3 (B,C).
- **Q2 threshold:** floors `_IVP_FLOOR_DEFAULT=50` / `_IVP_FLOOR_SEMIS=66`, memory-tunable
  (`iv_percentile_floor`). Index backtests only; semis level is a heuristic (be *more*
  selective → higher 66 floor). Refuted 2/3 (B,C).
- **Q3 application:** advisory + position-sizing, **not a hard reject**. CSP → cash is
  reserved, waiting for high IVP is ~free → be selective; CC → undeployed-premium/overhead
  favor continuous writing with IVP *sizing* delta/coverage. Refuted 2/3 (B,C).
- **Q4 Barchart field:** trust IVP (IVR spike-distorted; scrape is EOD/delayed so spike-
  reactivity is moot); weight IVP 70% / IVR 30%. Refuted 2/3 (B,C).

### 4d. New-module math (3-vote, 3-lens re-verify of corrected values, 2026-06-24)

These two research-agenda topics returned NEEDS-REWORK (2/3) in the original pass with
*correctable* defects. Their **corrected** values were re-verified here — both now hold
(0/3 refuted) and are safe to build from, unblocking BACKLOG G-012 / G-013.

**TOPIC-1 — options pricing & greeks → `optmath.py`.** `HOLDS-WC · 0/3 · conf high`
(formula HOLDS, reproducibility HOLDS, evidence HOLDS-WC).
- Closed forms (BSM-Merton, continuous-yield q) re-derived correct: `d1=[ln(S/K)+(r−q+σ²/2)T]/(σ√T)`,
  `d2=d1−σ√T`; greeks per the standard forms; theta annualized then ÷365 for per-day.
- **Key correction verified:** risk-neutral prob-ITM = **N(−d2)**, NOT `|delta|=N(−d1)`
  (TV2: 0.5992 vs 0.5297, ~7pp gap; the old 0.53 was the mislabel).
- Hybrid Newton-Raphson (σ₀=0.30) / bisection IV solve with guards [1e-6,5.0], `|vega|<1e-10`,
  `|err|<1e-6`, 100-iter cap → σ=0.20132. Discrete→continuous div `q=4·(D/S)`.
- **Test vectors reproduce** to stated precision (verifier recomputed TV1/TV2/TV3 from scratch
  with `math.erf`): TV1 price 10.4506, Δ 0.6368, vega 37.524, θ −0.01757/day, PCP put 5.5735;
  TV3 extrinsic 3.9592, div/extrinsic 10.4%.
- **Residual (evidence):** relabel the retained "4.7 iterations" figure (arXiv 2207.09033) as a
  **binomial-model** NR/AutoDiff benchmark, not the BSM-analytical-vega solver's count. Keep the
  two headline corrections: drop "~75% NR convergence" as a BSM claim (it's binomial); soften
  "BS2002 error <$0.05 single-stock" to "index benchmarks only; single-stock bounds unverified."

**TOPIC-6 — portfolio risk aggregation → `portfolio.py`.** `HOLDS-WC · 0/3 · conf high`
(all three lenses HOLDS-WC).
- Formulas re-derived correct: short-put exposure `= K·100·n` (full notional, gross/no-netting);
  stock `= S·n_shares`; long-option `= |delta|·S·100·n`; `BWD_i = delta_i(per-share)·beta_i·(S_i_spot/S_SPY)·multiplier_i`,
  additive; **delta is sign-NET across accounts** (short −0.30 put = **+0.30** position delta);
  `HHI = Σwᵢ²`, `Eff_N = 1/HHI`.
- **Threshold re-attributions verified against live sources:** per-name Guardfolio Watch >5% /
  High-Risk >15%; **drop the false FINRA attribution** (FINRA publishes no numeric concentration
  thresholds); BWD target **±100** SPY-equiv per $100k (optionsjive symmetric), not −50/+200;
  sector high-risk >35% (not >40%).
- **Residuals to close at build:** (A) TV1's `HHI 0.4776 / Eff_N 2.09` reproduces only under an
  undisclosed position split (63.3% / 25.3% / 11.4%) — publish the full breakdown. (B) `BWD +138.6` still
  omits the largest position's spot/beta/S_SPY and the other positions' inputs — add them. (C) for same-issuer-multiple-
  instruments (one name's stock + the same name's puts), Guardfolio's strict tier is High-Risk **>10%**, not the
  >15% single-stock row — document both tiers (at 63.3% the HARD BLOCK holds under either).

### 4e. Topic-4 rework — CSP gate & scorecard (deep-research fan-out, 2026-07-03 → CSP build lane eligible)

Supersedes the NEEDS-REWORK Topic-4 findings retired in §6 — those originals stay dead;
cite only what's below. Method: 5 angles (quant-formula-correctness, american-parity-bounds,
practitioner-threshold-sourcing, index-evidence-base, single-stock-transfer-and-tax),
20 sources fetched, 74 claims extracted, 25 load-bearing claims 3-vote adversarially
verified (23 confirmed, 2 killed), 102 agents, model-tiered per the house rule.

- **CSP-1 · P(assignment at expiry) is N(−d2), never |delta| = N(−d1)** — HOLDS, 12-0
  (4 merged claims, 3-0 each), conf high, confirmed by independent recomputation. BSM-Merton
  put: `P = K·e^(−rT)·N(−d2) − S·e^(−qT)·N(−d1)`; put delta = `−e^(−qT)·N(−d1)`; since
  `d2 = d1 − σ√T`, N(−d2) > N(−d1) strictly whenever σ√T > 0, and the gap **widens with T and
  IV — worst exactly for high-IV semis**. Anchor reproduced: 0.25-delta put, IV 44%, T=30/365
  → d1 0.6745, d2 0.5483, **N(−d2) 0.2917** (delta understates assignment probability ~15%
  relative; ~23% at IV 60 / 45 DTE). Sources: Wikipedia BSM (N(d₋) is P(ITM) under the
  martingale measure), GlobalCapital delta-vs-probability-of-exercise.
- **CSP-2 · American parity is a two-sided band, never an equality** — HOLDS, 11-1
  (3-0, 3-0, 3-0, 2-1), conf high. `S − K ≤ C_A − P_A ≤ S − K·e^(−rT)` (no-dividend);
  early exercise breaks static replication, so a European-exact parity check on single-stock
  options is invalid. Sources: NYU math lecture 8 p.4 (verbatim, with proof), Case Western
  ch.6, Damodaran, Hull §9.4 via FRM materials.
- **CSP-3 · Dividend adjustment hits the LOWER bound only** — HOLDS, 5-1 (3-0 NYU primary,
  2-1 corroboration), conf high. Implementable richness test:
  `S − PV(div) − K ≤ C_A − P_A ≤ S − K·e^(−rT)`, PV(div) = discounted ex-div amounts inside
  the option's life (e.g. ~$0.62/qtr for one dividend-paying semi). **Flag "puts rich" only when C_A − P_A sits BELOW the
  dividend-adjusted lower bound by more than transaction costs; values inside the band are
  consistent with no-arbitrage and prove nothing.** Source: NYU lecture 8 pp.5-6.
- **CSP-4 · Index-level put-writing evidence (what exists)** — HOLDS, 9-0 (3 merged claims),
  conf high, all figures verified against primary PDFs. Cboe PUT (ATM SPX puts, T-bill
  collateral, monthly roll): Ennis Knupp 1986–2008 10.32% ann. vs S&P 8.77% at ~36% lower
  stdev; ACG 1988–2011 Sharpe 0.68/Sortino 0.90 vs 0.35/0.50; Bondarenko 1986–2018 Sharpe
  0.65 vs 0.49. The strongest legitimately citable support for the premium-selling premise —
  **index level only**.
- **CSP-5 · BXM (covered-call) evidence is weaker and regime-dependent** — HOLDS, 9-0, conf
  high. HEK 2012: BXM Sortino 0.45 vs S&P 0.43 (near-parity); PUT dominates BXM in every study
  reporting both; and the **current Cboe BXM factsheet (as of 2026-05-29, ratios from Jul 1989)
  shows BXM Sharpe 0.55 / Sortino 0.75 BELOW the S&P 500 TR's 0.57 / 0.85**. "Covered calls
  beat the index risk-adjusted" does not hold unconditionally even at index level;
  time-window-sensitive — always cite with the as-of date.
- **CSP-6 · Transfer honesty (what does NOT exist)** — HOLDS, 18-0 (6 merged claims), conf
  high. Every supportive study is index-level, hypothetical, pre-tax/pre-cost. Full-text
  inspection of ACG 2012 + HEK 2012: **zero** mention of single-stock options, earnings gaps,
  correlated assignment, or assignment mechanics; ACG's tax section invokes §1256 treatment,
  which does NOT apply to physically-settled single-stock options. **The gate spec must label
  the premise "index-only evidence; transfer assumed, not demonstrated."**
- **CSP-7 · Single-name jump risk is real and quantified** — HOLDS, 3-0, conf high.
  Kapadia & Zekhnini (JFE 131(3), 2019): the entire annual average return of a typical
  individual stock accrues on roughly the **four days its price jumps**, and market-level
  jumps play no role — single-name returns are dominated by idiosyncratic discontinuities that
  BSM diffusion and index-level measures miss. For a put seller this is exactly the
  gap-through-the-strike loss mechanism; grounds the semis-specific tightening and treating
  N(−d2)-based EV as a lower bound on tail risk.
- **CSP-8 · Tax refinement** — HOLDS, 3-0, conf high, IRS Pub 550 primary. Premium from a
  short option that expires or is bought back is a **short-term capital gain** regardless of
  holding period — taxed at ordinary rates but **nets against capital losses** (which literal
  ordinary income would not); no §1256 60/40 for single-stock options. Use "STCG at ordinary
  rates" in all after-tax framing.
- **CSP-9 · NEGATIVE FINDING: zero sources survived for ANY numeric threshold or the
  CSP/CC/LEAP selection rule** — conf high (in the negative). Roll zones + "2-3 roll max"
  (themultiplier source is qualitative), 10% per-name WARN ("FINRA framework" was fabricated;
  Guardfolio is 5/15), IVR ≥ 30 entry, delta 0.20-0.30 / 0.20-0.25 semis, DTE 30-45, max_pct
  5% / 3-4% semis + 20-30% cash reserve, delta-yield band (correct floor ~9.6% at 0.20 delta,
  not 13%), and no-shares+IVR≥30→CSP / own-shares→CC / low-IVR+bull→LEAP. **Every one ships
  explicitly labeled AUTHOR-SYNTHESIZED HEURISTIC, warn-only/advisory; each enters §5c with
  that label at build.** Presenting them as sourced repeats the prior pass's failure.

**Pinned EV formula (maintainer recomputation, 2026-07-03 — resolves the run's discounting
caveat).** The prior mixed-convention form (`EV = N(d2)·prem_net − N(−d2)·expected_loss` with
an undiscounted K term against a dividend-discounted S term) is retired. Spec form, PV per
share:

    EV_PV = prem_net − P_BSM,   P_BSM = K·e^(−rT)·N(−d2) − S·e^(−qT)·N(−d1)

- Display decomposition: `P(assign) = N(−d2)`; `PV loss given assignment = P_BSM / N(−d2)`.
- Interpretation: **EV_PV > 0 ⟺ premium exceeds BSM-Merton model value** — a richness/edge
  measure, not expected profit; fairly-priced premium gives EV_PV = 0 by construction.
- Documented American caveat (accepted for a scorecard): N(−d2) is the *European* P(ITM) —
  early assignment (deep-ITM, dividend capture) raises true assignment frequency; and
  P_American ≥ P_European makes computed EV_PV an **upper bound**. Both biases are optimistic
  → marginal-positive EV is noise; require positive clearance (threshold author-synthesized,
  set at build).

Test vectors (erf-based Φ, full-precision compute, 4-dp display; reproduce independently
before any constant lands in code):

| TV | S | K | IV | DTE | r | q | prem_net | d1 | d2 | N(−d1) | N(−d2) | P_BSM | EV_PV | loss·assigned |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A (rich) | 100 | 92 | 0.44 | 30 | 0.045 | 0.000 | 2.00 | 0.7534 | 0.6273 | 0.2256 | 0.2652 | 1.7520 | **+0.2480** | 6.6053 |
| B (dividend payer) | 190 | 175 | 0.44 | 30 | 0.045 | 0.013 | 2.10 | 0.7359 | 0.6097 | 0.2309 | 0.2710 | 3.4286 | **−1.3286** | 12.6506 |
| C (hot semis) | 130 | 115 | 0.60 | 45 | 0.045 | 0.000 | 3.60 | 0.7136 | 0.5029 | 0.2377 | 0.3075 | 4.2619 | **−0.6619** | 13.8600 |

(Precision note: the §6 anchor's d2 prints 0.5483 here vs 0.5484 in the run — a 4th-decimal
artifact of rounding d1 before subtracting σ√T; N(−d2) = 0.2917 either way. Compute at full
precision, round only at display.)

**Killed claims — do not cite (house honesty):**
- "ACG 2012 warns against extrapolating to single-name strategies" — REFUTED 0-3. The paper is
  *silent*, not cautionary; the transfer caveat is ours (CSP-6), not theirs.
- AnalystPrep dividend-adjusted bound formulation — REFUTED 1-2; use the NYU form (CSP-3).

**Residuals carried to build/sign-off:** (A) early-assignment materiality for 30-45 DTE
slightly-OTM puts on low-div names (believed small; document, monitor); (B) no single-name
put-writing study exists in the verified corpus — index-only may be the literature's actual
ceiling (open question, not a fixable gap); (C) at build, generalize the covered-call
machinery via a strategy parameter — do not fork a parallel engine (agenda scope guard).

### 4f. Topic-5 rework — existing-LEAP & PMCC management (deep-research fan-out, 2026-07-03 → manage-position build lane eligible)

Supersedes the NEEDS-REWORK Topic-5 findings retired in §6 — cite only what's below.
Method: 5 angles, 21 sources fetched, 77 claims extracted, 25 load-bearing claims 3-vote
adversarially verified (20 confirmed, 5 killed), 103 agents, model-tiered. All test
vectors below independently recomputed by the maintainer (reproduce to 4 dp).

- **LEAP-1 · Dividend early-assignment rule** — HOLDS, 9 claims × 3-0 unanimous, conf
  high. **The best-sourced item in the Topic-5 corpus** (OIC, CBOE ×2, Fidelity, Options
  Playbook, TradeStation). For an ITM short call, early assignment becomes rational when
  remaining extrinsic — `C_short − max(S − K_short, 0)` — falls below the upcoming
  dividend. The trigger is the **ex-dividend date** (not earnings, not DTE); rational
  exercise happens the day BEFORE ex-date. Defensive action (LEAP-2, HOLDS 3-0, conf med):
  close/roll the short ITM call well before ex-date — **the manage gate needs two timers:
  earnings date AND ex-dividend date.**
- **LEAP-3 · Corrected BSM test vectors** — recomputed (prior vectors killed 3/3), conf
  high; maintainer-reproduced. r=0.04, q=0.00, European BSM (`C = S·N(d1) − K·e^(−rT)·N(d2)`,
  delta = N(d1); q=0 ⇒ no early-exercise premium for calls ex-dividends):

  | State | S | K | DTE | IV | C | delta | extrinsic | Gate action |
  |---|---|---|---|---|---|---|---|---|
  | A healthy deep-ITM LEAP | 185 | 130 | 310 | 33.00% | 61.5652 | 0.9228 | 6.5652 (10.66%) | delta ≥ 0.90 → roll-up candidate |
  | B post-rally roll eval | 220 | 130 | 280 | 42.00% | 95.6479 | 0.9552 | 5.6479 (5.90%) | evaluate roll targets below |
  | B-roll target K=160, 640 DTE | 220 | 160 | 640 | 42.00% | 84.9526 | 0.8357 | 24.9526 (**29.37%**) | **FAILS** 10% extrinsic filter |
  | B-roll target K=110, 640 DTE | 220 | 110 | 640 | 42.00% | 120.6173 | 0.9506 | 10.6173 (8.80%) | passes |
  | B-roll target K=120, 640 DTE | 220 | 120 | 640 | 42.00% | 112.7425 | 0.9324 | 12.7425 (11.30%) | marginal fail |
  | C drawdown | 148 | 130 | 200 | 38.11% (implied from mark 28.00) | 28.0000 | 0.7512 | 10.0000 (35.71%) | delta 0.75 > 0.70 floor → hold/review; loss 34/62 = **54.8%** is a separate loss-stop check |

  Prior pass's impossibilities confirmed: State B's stated price 93.50 sits **below the
  no-arbitrage floor** `S − K·e^(−rT)` = 93.9285 — no IV can produce it. Key structural
  lesson: **run the extrinsic filter on roll TARGETS, not just new entries.** Caveat:
  q=0 is wrong for dividend payers — set q per name at build; their marks embed
  early-exercise value European BSM omits.
- **LEAP-4 · PMCC breakeven is an approximation** — HOLDS-WC (3-0, 2-1, 3-0 merged), conf
  med. `BE = K_long + net_debit` is a **conservative upper bound**: at short-leg expiry the
  LEAP retains extrinsic, so true breakeven is generally BELOW the simple formula. Present
  as estimate, never exact.
- **LEAP-5 · PMCC max loss = net debit** — HOLDS-WC, 2-1, conf med (tastytrade). Long leg
  has lower strike AND longer expiry → C_long ≥ C_short in all states → loss ≤ net debit.
  **DOWNGRADE:** the keeper inequality `(K_short − K_long) + C_short > C_long_debit`
  (guaranteed-profit-if-called) is mathematically sound but NO source states it — label
  AUTHOR-SYNTHESIZED (payoff-arithmetic derivation). Max-loss excludes early-assignment
  complications — which is exactly why LEAP-1 runs alongside.
- **LEAP-6 · Short-call delta band, honestly re-attributed** — HOLDS 3-0 ×2 (attribution),
  conf med. TradingBlock's PMCC guide is the ONLY verified numeric source: stay **below
  0.30** (0.15 floor for premium adequacy); **above 0.35** is where assignment risk rises
  quickly; 0.30-0.35 is a gray zone. OraniaTech contains NO short-delta range (verified
  negative). FRAMEWORK §2's 0.20-0.30 (0.15-0.25 near earnings) is consistent but
  single-sourced + author-tightened.
- **LEAP-7 · Long-leg delta band** — HOLDS 3-0, conf med. TradingBlock: delta > 0.75,
  > 0.90 flagged capital-inefficient (≈ full stock value); Option Alpha / TradeStation /
  daystoexpiry converge on 0.70-0.85/0.90. Supports the keeper "roll up at ≥ 0.90, reset
  to 0.75-0.82" as **practitioner-heuristic** (FRAMEWORK §2's 0.80-0.85 floor for semis
  stays the author-tightened variant, CL-12).
- **LEAP-8 · Loss-stops separated** — HOLDS 3-0, conf med. PMCC stop (daystoexpiry) is in
  **underlying-stock-decline** terms: cut on 15-20% stock drop with no recovery signs; exit
  fully on 20%+ with IV collapse; the source explicitly has NO LEAP-percentage trigger
  (verified negative). The 50%-LEAP-loss stop is standalone-LEAP guidance from a different,
  un-reverified source — for the manage gate it ships AUTHOR-SYNTHESIZED if kept.
- **LEAP-9 · Tax, partially verified** — STCG on short premium HOLDS 3-0 against the
  controlling statute, 26 U.S.C. §1234(b). **WEAKER than before:** the Pub-550 >1yr-LTCG
  citation was refuted 1-2 and the qualified-covered-call/straddle "rolling resets the LTCG
  clock" mechanism was **refuted 0-3** — the LTCG-clock warning ships as an advisory
  "consult tax guidance" flag, never as sourced fact.
- **LEAP-10 · Transfer honesty** — HOLDS 3-0, conf high. BXM is an index buy-write with no
  LEAP leg and no diagonal; the 65-75% win-rate / 24-36% return figures are INDEX-ONLY,
  TRANSFER NOT DEMONSTRATED for single-name semis PMCCs (same posture as §4e CSP-6).
- **LEAP-11 · Short-leg DTE is now fully author-synthesized** — the 45-60-DTE-variant
  rescue was REFUTED 0-3; neither the 45-DTE ceiling nor the variant has any verified
  source. The 21-45 window ships AUTHOR-SYNTHESIZED.
- **LEAP-12 · Killed-claims register (do not cite):** Pub 550 >1yr LTCG (1-2);
  qualified-covered-call LTCG-preservation / "rolling resets the clock" (0-3);
  projectoption max-loss sourcing (1-2 — use tastytrade); TradingBlock LEAPS-strategy
  article as a short-delta source (0-3 — the PMCC article is the correct source);
  daystoexpiry DTE-scaled delta bands + 45-60 variant (0-3). Unresolved minor: the
  theoptionpremium $13.50 example got no coverage — correct to $13.50 or drop.

**Unverified keepers (carried, NOT re-verified this pass — not refuted either):** the
earnings-management rules (close short leg before every print; hold LEAP through earnings
unless IVP > 80 AND extrinsic ≥ 20%; net position is long-vega so crush harms), LEAP DTE
roll threshold (90-120), extrinsic < $1.00 entry filter, 50%-profit short roll, defensive
roll-up. All ship as author-synthesized/practitioner rules pending a future pass.

**Source-tier honesty:** LEAP-1 (dividend rule) is the only finding with exchange/industry
primary sourcing + a statute-verified tax claim; everything else rests on broker-education
and practitioner blogs — label accordingly in FRAMEWORK §5 at build.

### 4g. Screener ranking signal & adverse selection (deep-research fan-out, 2026-07-06 → Discover/G-017 build eligible)

103-agent run (5 angles → 21 sources → 68 claims → top 25 verified 3-vote): what should
a deterministic income-candidate screener over ~25 liquid single-name tech/semis **rank
on**, and what adverse-selection traps must it avoid? 13 confirmed / 12 killed. The
run's defining pattern: **structure survived, magnitudes died** — every headline
profitability figure (Goyal–Saretto's 21.9%/mo gross long-short straddle return, Cao–Han
net-of-cost figures, Ruan's robustness confirmation) was refuted 1-2 or 0-3. So the
IV−RV spread ships as an **ordering signal with no expected-edge claim attached**.

- **SCR-1 · Cross-sectional beats time-series — and it's the only ranker with evidence** —
  3-0 (methodology) / 2-1 (single-name applicability), conf high. The single-name academic
  base (Goyal & Saretto JFE 2009; Ruan JFM 2019: 5,069 stocks, ~396/mo, OptionMetrics/CRSP,
  Fama-MacBeth) is built on **cross-sectional decile sorts on the RV−IV spread across
  names**, not on comparing a stock's IV to its own 52-week history. *(Ruan is cited here
  for its verified study-design description only — its substantive RV−IV robustness
  confirmation was killed 1-2, see the register below.)* **No direct single-name
  academic validation surfaced for IV percentile/rank, BSM EV-net-of-costs, or premium-yield-
  per-assignment-risk as cross-sectional rankers** (absence of evidence, noted as such).
- **SCR-2 · The IV−RV signal is not an earnings artifact** — 3-0, conf high. Earnings dates
  ≈5% of observations; removing them — or every observation with earnings anywhere in the
  formation/holding month — has "no material impact" (verified verbatim in the G&S full
  text). The downstream earnings hard gate (FW-1.2) **complements** the ranker; the ranker
  retains meaning net of the gate.
- **SCR-3 · Liquidity floor is evidence-backed** — 2-1, conf med. The apparent mispricing
  concentrates in illiquid, wide-spread options where it is **not economically capturable**
  (G&S §3.6: illiquid tercile 23.9%/mo at mid → insignificant/negative at effective spreads;
  liquid tercile retains 8.2%/mo, pre-2005 data; the 2022+ IPCA follow-up reads much of the
  illiquid "excess" as risk compensation — reinforcing the floor). A ~25-name mega-cap
  universe applies this filter implicitly; keep `chain_liquid` as a hard screen anyway.
- **SCR-4 · Effective spreads for patient execution <40% of quoted** — 3-0, conf high
  (Muravyev & Pearson RFS 2020, single-name microstructure). Cost/EV framing should use
  effective, not quoted, spreads for a patient retail seller. (The companion "average
  effective spread one-quarter smaller" claim was killed 1-2 — cite only the timed-execution
  figure.)
- **SCR-5 · Idiosyncratic vol is a second, distinct richness dimension — and it's
  compensated risk** — 2-1, conf med (Cao & Han JFE 2013, full-text verified: IVOL
  coefficient more than doubles controlling for the G&S spread). Non-overlapping information
  vs IV−RV, but the IVOL premium compensates exactly the firm-specific risk an unhedged
  CC/CSP seller bears — **never rank on it**; net magnitudes NOT endorsed (killed 1-2/0-3).
- **SCR-6 · Adverse selection #1 — skew richness is bad news, not free premium** — merged
  2-1/2-1/3-0, conf med (Xing, Zhang & Zhao JFQA 2010). Steepest single-name smirks
  underperform flattest by ~10.9%/yr risk-adjusted (~6mo persistence) and mark the **worst
  next-quarter earnings shocks**; mechanism (3-0): informed negative-news traders prefer OTM
  puts. Put-skew steepness is a **veto/red flag, never an attractiveness input** — and it
  adds information beyond the earnings-date gate (predicts bad news a quarter out).
  1996–2005 sample; live magnitude likely ~halved by anomaly decay.
- **SCR-7 · Adverse selection #2 — parity deviations mark information risk** — 2-1, conf
  med (Cremers & Weinbaum JFQA 2010). Put-call parity deviations concentrate in
  information-risk names (size-controlled); a name rich because **puts are bid vs calls** is
  disproportionately a name someone knows something bad about. Directional (call−put IV)
  signal — not interchangeable with ATM VRP richness; effect declined over the sample.
- **SCR-8 · Adverse selection #3 — IV run-ups are firm-specific directional information** —
  3-0 + 3-0, conf high (An, Ang, Bali & Cakici JF 2014, full-text verified). Prior-month
  call-IV spikes → higher next-month stock returns (~1%/mo Q5−Q1); put-IV spikes → lower
  (~60bp/mo net); predictability "almost all" idiosyncratic (t>7.0; systematic components
  insignificant). Implications: (i) a name whose IV just spiked — what an IV-rank or
  premium-yield ranker rewards — has likely priced firm-specific news the stock hasn't
  absorbed (put-side spikes = downside, worst case for CCs and CSPs alike); (ii) the
  idiosyncratic locus independently re-confirms CL-5's no-index-transfer posture.
- **SCR-9 · Earnings-jump IV is systematically overpriced → the event gate is a RISK
  control, not an EV improvement** — 3-0, conf high (Dubinsky, Johannes, Kaeck & Seeger
  RFS 2019: implied EAD jump vol > realized uniformly across 2000–05/2006–10/2011–15,
  standardized returns 0.94/0.92/0.91). The FW-1.2 gate **forgoes on-average-positive
  seller EV to avoid the largest single-name jump exposures** — the right trade for an
  unhedged retail account, and it should be said that way. Also confirms IV richness peaks
  mechanically around events: any IV-level/premium-yield ranker without the gate
  systematically top-ranks imminent-earnings names.

**Killed-claims register (do not cite):** G&S 21.9%/mo gross long-short return and
"robust across conditions" (1-2 each, ×3 variants); Cao–Han net-of-cost 0.79%/0.17%/mo
and "concentrated in illiquid low-priced stocks" (1-2, 0-3); Ruan's RV−IV
delta-hedged-return robustness confirmation (1-2); An et al. reverse (return→option)
predictability (1-2); IVol-puzzle concentration via option-signal interaction (1-2);
Muravyev–Pearson average-trader effective spread "one-quarter smaller" (1-2).

**Construct-mismatch caveat (carried into FRAMEWORK §7):** the literature measures
delta-hedged option / straddle returns on ~1-month horizons — not CC/CSP/PMCC P&L with
assignment mechanics and tax drag. And in a pre-filtered ~25-name mega-cap universe,
cross-sectional IV−RV dispersion is far narrower than the ~400–3,900-name academic
samples — **within-universe signal-to-noise is untested** (open debt). The ranker is
therefore advisory ordering, LOW confidence on within-universe discrimination, and the
advice layer says so.

---

### 4h. Held-longs momentum-break defensive trigger (deep-research fan-out, 2026-07-06 → G-019 build eligible as a conversation trigger)

106-agent run (6 angles → 23 sources → 75 claims → top 25 verified 3-vote): should the
advise workflow encode a momentum-break check on HELD long deltas (deep-ITM LEAPs,
shares) that triggers an overwrite/hedge conversation — which signals, what response,
what thresholds? 14 confirmed / 11 killed. Motivating incident: a held semiconductor name broke down
(double-top failure + distribution volume + close below 20-day SMA + elevated IV, then a
sharp two-session drop; no prompt fired). The run's verdict: **the signals do not
survive as calibrated auto-triggers, but the conversation-trigger design does** — cheap
false positives by construction, defensive response defaulting to premium-selling.

- **HLD-1 · No academic validation for a 20-day-SMA / single-stock break trigger; the
  classic MA-rule result failed out-of-sample** — 3-0 / 3-0 / 2-1, conf high. Brock/
  Lakonishok/LeBaron 1992 tested DJIA-aggregate only (1897–1986; short legs 1/2/5d vs
  50/150/200d — no 20-day SMA, no single stocks). Fang/Jacobsen/Qin 2014 re-ran the
  identical 26 BLL rules out-of-sample (1987–2011): no predictability, edge disappears
  *abruptly* — authors attribute the in-sample result to statistical bias, not markets
  becoming efficient. (The stronger blanket claim "technical rules don't predict stock
  moves" was itself killed 0-3 as overreach — what survives is the non-replication of the
  specific BLL set and the absence of any 20-day/single-stock calibration to cite.)
- **HLD-2 · Downward pattern breaks are wrong (no ≥10% follow-through) 26–49% of the
  time, regime-dependent** — 3-0, conf med (Bulkowski, ~13,932 patterns; 26% failure in
  the 1990s bull, 49% in 2003–2007; blog-hosted, data ends 2007 — treat as illustrative
  of regime dependence, not a current calibration). Design consequence: the trigger must
  be **cheap to be wrong about** — a conversation prompt / premium-selling response, not
  forced selling or put-buying. (A double-top-specific "~1/3 bust" rate was killed 0-3 —
  do not hardcode it.)
- **HLD-3 · Volume confirms severity, not direction-correctness** — 3-0 / 3-0, conf
  high (O\'Neil Global Advisors, ~197,000 US breakouts 1995–2021, 63-day window): hit
  rate is FLAT (~57%) across volume buckets while follow-through alpha rises
  monotonically (0.67% → 2.79%; ≥150% volume change ≈ 2.5× the 50-day average volume
  earns ~2.5× baseline alpha). **Caveat: upside breakouts** — transfer to downside
  distribution days is directional-inverse and unproven. Treat a distribution-volume
  flag as a severity weight on the prompt, never a precision gate.
- **HLD-4 · Post-break defensive response: premium-selling over protection-buying**
  — **DEMOTED 2026-07-28 to a HOUSE CONVENTION. No longer evidence-backed at
  single-name scope.** Original grading (2-1, conf med) rested on covered calls
  outperforming protective puts in every year but one on **SET50 INDEX options
  2021–2025**, corroborated by **BXM vs PPUT** and Foltice. Every magnitude claim was
  already killed (IV-coefficient asymmetry 0-3; matched-return BXM-vs-collar Sharpe
  superiority 0-3).

  **Why it was demoted.** Every source is an **index benchmark**, and this document's
  own standing rule (FRAMEWORK "Honesty", CL-5) says index evidence does not transfer
  to single-name tech — *"citing BXM/AQR to justify a single-name semis constant is a
  category error."* HLD-4 was doing exactly that and the contradiction went unnoticed
  for three weeks. The 2026-07-28 bear-sleeve run made it unmissable: BS-1 (3-0)
  established that the whole PPUT/BXM corpus measures a **systematic always-on overlay
  on a long book**, not a discretionary response to a break; BS-2 confirmed the
  transfer *direction* but killed the magnitude 0-3; BS-9 (2-1) found the index
  variance premium underneath these benchmarks statistically indistinguishable from
  zero since ~2012, which is most of the SET50 window.

  **What survives:** the ordering may still be used as a **house default for what to
  DISCUSS first** — it is cheap, reversible, and consistent with the user's stated
  income-first preference. It must be labelled house convention, exactly like HLD-7.

  **What must NOT be used:** the rationale *"buying puts when IV is already elevated
  is worse."* That is BS-6 (Israelov & Nielsen 2015), **killed 0-3** in the same run —
  a daily **delta-hedged index** put position, which strips out the directional payoff
  a protective put exists to provide. It was cited to the user on 2026-07-28 before this
  was known. See `research/2026-07-28-bear-sleeve-entry-rules.md` §3a/§6.
- **HLD-5 · IVR / IVP formulas are safe to implement verbatim** — merged 3-0 ×4, conf
  high. IV Rank = (current − 1y low)/(1y high − 1y low)×100 (min-max on ATM IV); IV
  Percentile = % of trailing-year days with IV below current. Stable, uncontested
  industry definitions (Barchart, tastytrade, Schwab + 5 independent sources).
- **HLD-6 · "Elevated IV" = IVR > 50 is a convention, not a calibration** — 3-0 / 2-1,
  conf med. The tastytrade-origin IVR>50 sell-side rule is broadly corroborated; the IVP
  analog varies across equally credible sources (30/50/70/75 all appear — a claimed
  calibrated IVP>70 covered-call threshold was killed 0-3). Hardcode only with a
  convention-flag comment; the existing G-011 floors (50/66) remain the selling gate.
- **HLD-7 · The V-bounce strike-placement rule is uncited (not refuted)** — 3-0, conf
  high that it is uncited. "RSI rising off oversold → place the short call ABOVE the
  nearest swing high and 50-day SMA, accepting less premium" appears nowhere in the
  strike-selection literature examined (which is delta-rail/ATR/yield mechanical, with
  zero market-condition differentiation). Ship, if at all, as an explicit **house
  heuristic** labeled as such to the user — never presented as evidence-backed.

**Killed register (selected):** BLL buy-vs-sell return spread as momentum-break support
(1-2); blanket "no technical predictability" (0-3); IV-coefficient asymmetry CC-vs-PP
(0-3); matched-return BXM Sharpe superiority over collar/put (0-3); stop-loss rules
beating buy-and-hold in equities (0-3); double-top bust rate ~1/3 (0-3).

**Honest posture carried into the build:** (1) nothing conditions on the exact compound
setup (double-top + distribution volume + SMA break + elevated IV in one semi name) —
the trigger logic is assembled from adjacent evidence; (2) **signal stacking is
untested** (no surviving source tested combinations — the design choice the trigger
hinges on is open debt); (3) the motivating-incident counterfactual is a single anecdote, not an
expected value; (4) all technical thresholds (SMA period, volume multiple) ship as
author-synthesized house heuristics, labeled in code and to the user.

---

### 4i. Asia-semis overnight "early warning" (deep-research fan-out, 2026-07-06 → G-023 resolved: retire as signal, keep only as sigma-scaled context flag)

105-agent run (5 angles → 23 sources → 61 claims → top 25 verified 3-vote): does a
"check SK Hynix/Samsung overnight" step belong in the first-session-of-day workflow
(replacing the retired 6am Cowork alert), and is ±4% the right threshold? 8 confirmed /
17 killed — an **honest negative**. The claim this run tested is the user's
`asia-premarket-early-warning` memory; per UPDATING.md §2 step 7, surface this verdict
to her rather than silently rewriting her memory.

- **ASIA-1 · The core lead-lag claim did not survive** — refuted set mostly 0-3, conf
  med (negative by construction). Every directly-on-point claim failed: cross-listed
  overnight-move→NYSE-open effects (0-3), same-day KOSPI→US-semis contagion (0-3),
  Micron co-moving with the Korea selloff (1-2), and the Granger/VAR spillover
  literature in BOTH directions (US-led asymmetry also 0-3). Within this run the
  Asia-leads-US claim is **unverified, not affirmatively disproven** — but nothing
  survived that establishes the predictive channel.
- **ASIA-2 · US overnight-return dynamics are microstructure, not foreign information**
  — 2-1 / 2-1, conf med (NY Fed primary). Dealer inventory-risk compensation explains
  the overnight drift; the opening reversal is a distinct phenomenon; and the NY Fed's
  2026 follow-up shows the overnight drift itself has averaged ~zero since 2021.
  (Index-futures evidence, not single names — noted.)
- **ASIA-3 · Gap continuation is small, temporary, and likely uneconomic** — 2-1 / 2-1,
  conf med. Index-level open-to-close continuation after overnight gaps: 0.30–0.58%
  gross of costs, 54–60% win rates (2010–2019); the "not fully priced by the open" and
  "reliably exploitable" versions were killed (1-2 / 0-3). Best-supported inference: by
  9:30 ET a big Korea move is essentially in US premarket/futures — the step's value is
  **risk posture and context, never directional timing**.
- **ASIA-4 · A fixed ±4% cutoff is econometrically the wrong design** — 3-0, conf high
  (Kothari & Warner, canonical): detection power is inversely related to the security's
  own return variance; the Patell/BMP standardization tradition exists precisely because
  fixed-magnitude cutoffs have unequal power across volatility regimes. If any flag is
  kept, it should be **volatility-scaled (≈2–3× trailing 20-day daily-return sigma)**.
- **ASIA-5 · The 2026 regime makes ±4% routine noise** — 3-0 / 3-0, conf med (press,
  multiply corroborated): KOSPI −10% single session 2026-06-23 (one of four 2026
  circuit-breaker events); Samsung −9.06% and SK Hynix −14.57% on 2026-07-02. Direction
  note: the 7/02 event was **Wall Street's chip rout spilling into the next Asia
  session** — the opposite of the memory's causal claim.
- **ASIA-6 · Background only** — 2-1, conf low: markets are multilaterally
  interconnected (Eun & Shim 1989) — carries no weight on the Korea-semis question; the
  same paper's US-led-asymmetry finding was killed 0-3.

**Killed register (selected):** cross-listed overnight-information open effects (0-3);
open-concentrated overnight-information absorption (0-3); same-day Korea→US contagion
(0-3); MU −12% co-move figure (1-2); gap-momentum exploitability 1928–2018 (0-3);
bad-news-priced-faster asymmetry (0-3); DRAM-oligopoly guidance-spillover magnitudes —
**nothing survived** (research question (c) unanswered).

**Decision:** G-023 resolves as — do NOT re-stand the 6am alert or encode an
"actionable signal" step. Optional 30-second context flag at first session of day,
sigma-triggered (2–3× trailing sigma, author-synthesized window), informing risk
posture (sizing caution, deferring premium sales on elevated vol) only. Surface the
verdict to the user so she can reconcile her `asia-premarket-early-warning` memory.

---

### 4j. LEAP-entry lens — buy-side IVP & entry criteria (deep-research fan-out, 2026-07-06 → dual-lens build eligible, criteria ship as labeled conventions)

105-agent run (6 angles → 22 sources → 78 claims → top 25 verified 3-vote): should the
screener run a second "LEAP-entry lens" (low IVP + value screen) alongside the
premium-selling lens, and are the drafted core-LEAP entry criteria (RISK-LEVELS.md)
evidence-backed? 15 confirmed / 10 killed. Verdict: **the lens is defensible as design
— catching names the selling gate rejects — but no drafted criterion is evidence-backed
at LEAP tenor**; all are practitioner convention at best, and the IVP gate demotes from
hard gate to soft preference.

- **LEAP-1 · No academic validation for low-IVP entry on 18–36mo high-delta calls** —
  5 constituent claims all 3-0, conf high. The canonical IV-signal literature (Goyal &
  Saretto 2009; Cao & Han 2013; Coval & Shumway 2001; Vasquez 2017) is built on ~1–2
  month ATM, delta-neutral/straddle positions (longest leg avg ~221 days, capped 360).
  Every claim asserting short-dated IV-cheapness signals transfer to longer tenors or
  long calls was killed 0-3 (incl. Jones & Wang: IV-slope predictability "vanishes
  almost completely" by ~2-month maturities).
- **LEAP-2 · 30-day IVP is an unvalidated proxy for LEAP-tenor cheapness — direction of
  the proxy error unknown** — 3-0 on the gap, conf high (in the absence). Term-structure
  evidence stops ~12 months; even the intuitive "LEAPs are structurally richer via
  contango" claim was killed 0-3 (twice). No validated alternative cheapness measure
  surfaced.
- **LEAP-3 · Structural headwind: being net long options pays a negative VRP** — 2-1,
  conf med (Coval & Shumway: zero-beta ATM index straddles ≈ −3%/week, 1986–1995;
  index-level, short-dated — bounds, not measures, the cost). Bite is proportionally
  small at 0.75–0.85 delta (little extrinsic/vega) — the same fact that shrinks the
  payoff of a low-IVP entry gate.
- **LEAP-4 · Low/normal-IV entry is a convergent practitioner heuristic — qualitative
  only** — 3 constituents each 2-1, conf low. Three options-education sources endorse
  buying LEAPs at low/normal IV rank; none gives a numeric threshold, backtest, or
  tenor-mismatch treatment (and part of the "consensus" is one author repeating
  himself). A blog IVP<30 threshold was killed 0-3. **The drafted IVP<40–45 ships as a
  soft preference, author-synthesized, never a hard gate.**
- **LEAP-5 · 0.70–0.85Δ / 18–30mo is the recognized stock-replacement convention — no
  backtest behind it** — 3-0/2-1/2-1, conf med. The drafted 0.75–0.85 band sits inside
  the consensus; the drafted 36-month upper bound slightly exceeds the cited 18–30
  range. (Several sharper delta-band claims from individual blogs were killed 0-3 —
  cite the convention, not any single source's band.)
- **LEAP-6 · Staged entry: equity evidence only, directionally favors lump-sum on EV**
  — 3-0/2-1/2-1, conf med. DCA beat lump-sum only ~36% of windows for funds / ~53% for
  single stocks (Italy 2003–2012); lump-sum: higher mean, ~double dispersion; a 2025
  preprint shows DCA is not even risk-minimizing on its own terms. **Nothing tests
  theta-bearing instruments** — for long options the delayed tranche pays theta, so
  staging is a dispersion-control choice, not an EV improvement; present it that way.
- **LEAP-7 · "Cheap vol + cheap valuation" is two independent filters, not a studied
  combination** — no surviving claim addresses the joint screen (conf low / gap). The
  support-level (200d SMA) and value-screen (fwd P/E, PEG) criteria were effectively
  unresearched in this run — no surviving evidence either way.

**Killed register (selected):** IV-term-slope forecasting long-dated returns (0-3);
cheap-vol cross-section transferring to long calls (0-3); profitability scaling with
maturity (0-3); IVP<30 buy threshold (0-3); two contango/term-structure structural
claims (0-3); three single-source delta-band prescriptions (0-3).

**Honest posture carried into the build:** absence of evidence, not evidence of
absence; all positive support is blog-tier 2-1; every numeric threshold is
author-synthesized and must be labeled so in code, docs, and to the user; the VRP
headwind is a directional caution only. RISK-LEVELS.md core-LEAP criteria gain a
research-basis pointer to this section.

---

### §4k. Rolling a deep-ITM short call UP: high IV is the better moment, not the worse one

**Status: DETERMINISTIC CALCULATION, not a vote.** Established 2026-07-29 by
recomputing a real roll with `optmath` at three IV levels — there is no 3-vote
tally here because nothing was researched; the numbers are BSM output and can be
re-derived at will. Recorded in §4 because it is a **strategy rule** and
SKILL.md:172-176 requires those to land here rather than in a memory body. It
previously existed only in a gitignored fact (audit F-A6).

**The rule.** A roll-UP buys back a **deep-ITM** call (mostly intrinsic, low vega)
and sells a **further-OTM** call (all extrinsic, high vega). An IV crush therefore
takes proportionally far more out of the leg being **sold** than the leg being
**bought back**, so the net debit **WIDENS** as IV falls.

Measured on a deep-ITM Jan-2027 short call at ~170 DTE, strike ~10% below spot,
rolling up ~7%:

| IV | buy back ITM leg | sell OTM leg | net |
|---|---|---|---|
| ~80 | $117.67 | $86.94 | debit $30.73 |
| ~60 | $96.56 | $63.26 | debit $33.30 |
| ~50 | $85.99 | $51.20 | debit $34.79 |

The OTM leg loses 41% of its value from IV 80 → 50; the ITM leg loses only 27%.

**Correction it supersedes.** A 2026-07-16 note said a roll-up should *wait for
the post-print IV crush*. **That is backwards.** "Wait for the crush" is sound
for **opening** new short premium and wrong for **rolling a deep-ITM short call
up**. Generalises to any deep-ITM short call, not one name.

**What it does not change.** A roll-up is still normally rejected: it is a
**debit**, and the one-roll budget rule exists precisely to stop a single roll
being spent on a debit; and it raises the effective exit, so it only pays on a
directional recovery — risk management in name, a bet in substance. This entry
changes the *timing* reasoning only, never the recommendation.

### §4l. An UNSCORED value leg is not a passing leg — never report a leg tally

**Status: PROCESS RULE, not a vote.** Established 2026-08-02 after a name that had looked like
a good CSP candidate turned into a reject.
Recorded here rather than in a memory body per SKILL.md — it is a reporting rule
that governs how every future fundamentals run is presented.

**The failure.** The fundamentals run on that name (2026-07-30) returned "**3 legs PASS**, the value leg
CANNOT BE SCORED, competitive position UNEXAMINED." Reported as a tally, that reads
as 75% passing. In fact QF-001's **value screen is the primary gate**, and it had no
verdict at all. The deterministic post-run close, done the same day, returned
**FAIL — PEG 2.86–3.03**, worse than another name that had already failed. Nothing about
the name decayed in between; the deciding leg simply went from blank to scored.
The quality legs were and are excellent (ROIC 58.6% vs WACC 10.2%, real buybacks),
which is exactly what makes the tally framing persuasive and wrong.

**The rule.** When a fundamentals run leaves the value leg unscored:
1. Do the **deterministic post-run close FIRST**, before presenting anything.
2. If it cannot be closed yet, report "**the deciding gate has not been evaluated —
   there is no verdict**." Never a pass count, never "3 of 4."
3. An unscored gate is **not** a neutral gate and **not** a partial pass.

**Why this is a rule and not an incident.** This is the **third consecutive
recurrence**: one earlier name's file records "the gate's value screen … produced no surviving
claims"; another's records "the valuation half … produced zero claims that
survived verification." Both were also closed by hand afterwards. The deep-research
harness **reliably cannot score valuation** — paywalled forward estimates are the
usual cause. Treat any fundamentals run as **incomplete until the manual close is
done**; that close, not the run, is what decides these names. See §6 for the
standing debt this implies.

**Corollary — the income lens and the ownership gate can disagree indefinitely.**
The name still ranks near the top of the income screen (VRP ~+20 pts, uptrend, no event
until ~Nov) and will keep doing so. For a CSP the operative test is FW-1.6
assignment-acceptable (CL-14), which is the leg that fails. A name can be a
permanent income-screen fixture and a permanent acquisition reject at once.


### §4n. The PEG fail line for LEAP entries: no evidence-backed threshold exists — an OWNER parameter, pinned deliberately (deep-research lite, 2026-08-06)

**Run:** `wf_59b23613-456` (lite tier, 56 agents, 0 errors) · 10 confirmed / 2 killed (both
killed claims were the STRONGER-form versions — monotonic PEGR dominance and affirmative
quality-multiple mean-reversion — exactly the predicted adversarial outcome).
**Refresh-by: 2027-02-06** (or immediately if a tenor-matched 1-3yr compression base-rate
study surfaces). Decision served: pinning her PEG fail/marginal lines as explicit owner
parameters after the recorded drift (1.4 used on one run, 1.6 on a later one; G-032's
root finding).

**Verdict: the number is hers, not the literature's — but the gate itself and
stricter-at-fixed-tenor are both directionally supported.**

1. **No study tests or validates ANY specific PEG cutoff** (3-0, Wang, *NAJEF* 2020 — the
   only formal peer-reviewed PEGR backtest found): quantile-rank sorts only; no 1.0/1.5/2.0
   line anywhere in the design. Even "returns vary smoothly" must be held loosely — the
   monotonic-dominance claim died 0-3.
2. **PEG's growth denominator is a documented failure mode** (3-0, same paper): the
   analyst-estimated growth rate "partial explains the PEGR vague return pattern" — the
   paper's own motivation. Matches this repo's live observations (one name closed at 0.73-4.31
   depending on construction; another at 0.87-1.75). ANY pinned line inherits this: the
   construction (which EPS basis, which growth horizon) must be pinned WITH the number.
3. **Multiple compression at elevated multiples is real but SLOW** (merged 2-1/3-0 ×3,
   De la O/Han/Myers, *JFE* 2025, US stocks 1963-2020): ~75% of P/E dispersion resolves into
   future RETURN differences, only ~25% into realized growth — high-multiple stocks de-rate
   rather than grow into it. BUT convergence happens ~years 6-7, "not immediate." For an
   18-36mo expiry the compression risk is real and its timing UNPREDICTABLE inside the
   option's life — the asymmetry that justifies LEAP entries being STRICTER than share
   purchases at the same valuation (a holder can wait out a de-rating; the option cannot).
   Caveat: secondary-source verified (university-press coverage of the JFE paper); an
   unresolved academic tension with Cohen/Polk/Vuolteenaho's B/M decomposition is on record.
4. **Quality-tiering (base 1.6 / exceptional 2.0) has NO empirical backing** (merged
   2-1/3-0 ×4, AQR QMJ primary text): the valuation premium on quality is "puzzlingly
   modest," time-varying (troughs: pre-1987, Feb-2000, GFC), framed by the authors as an
   unresolved anomaly — and the paper contains no PEG, no cutoffs, no 1-3yr entry-timing
   analysis. It cannot underwrite a higher ceiling for quality names. (Held in negative
   form only; the affirmative "quality multiples mean-revert" reading was refuted 0-3.)
5. **Nothing documented exists on valuation gates for long-dated option entries
   specifically** (synthesis) — question 5 returned zero practitioner sources. Absence of
   evidence, noted as such.

**Design implications adopted:** (a) keep a valuation gate — directionally justified;
(b) fixed tenor argues conservative, NOT permissive — the "am I too cautious?" answer from
the evidence is "strictness has a structural rationale at this tenor"; (c) no quality tier;
(d) the pinned line is a CONSISTENCY DEVICE against drift, documented as owner preference —
never presented as empirically derived (RSI-38 precedent). The pinned values live in the
`value-ladder-params` memory fact (machine-readable; created at her pin). Construction
pinned with the number: forward P/E on next-FY consensus EPS ÷ consensus forward EPS growth,
with the multi-construction spread REPORTED whenever it straddles the line (§4l companion).

**Open questions (recorded):** tenor-matched 1-3yr compression base rate above ~25x forward;
Lynch PEG=1 provenance (never independently verified!); whether any PMCC/LEAP practitioner
literature documents an entry valuation gate; whether the 75/25 decomposition holds at
1-3yr horizons.

### §4m. Selling single-name earnings vol: NO verified edge net of costs — `event_vol_sale` stays shut (deep-research lite, 2026-08-02)

**Run:** `wf_6ed6ebc4-366` (lite tier, 56 agents, 0 errors) · 13 sources → 58 claims → 12 verified
3-vote → **5 confirmed / 7 killed**. **Refresh-by: 2027-02-02** (or immediately if a
2022+ single-name replication of Liu et al. surfaces). Decision served: whether the dormant
`event_vol_sale` FW-1.2 bypass should ever open.

**Verdict: the door stays shut.** The verified evidence does not support unconditional
single-name earnings-vol selling:

1. **Pre-earnings IV is well-calibrated to the realized gap** (3-0 ×2, Lipkin/Tatevossian/K M,
   *Journal of Risk* Jan 2025): "in most cases the options market does a good job of predicting
   the (magnitude of the) price impact of the earnings event" — with significant outliers. No
   systematic IV-crush edge is asserted by the primary source; it studies calibration, not
   seller profit.
2. **Unconditional straddle selling across single-name earnings is NOT profitable net of
   transaction costs** (3-0, Liu/Mao/Tang/Zhou 2023, 357 S&P 500 firms, 3,812 announcements,
   2010–2021): "Due to the existence of transaction costs, investors are not able to make
   profits with selling straddle strategies." The conditional-filter edge (high ex-ante risk
   premia) is directionally suggested only — its quantified form (0.56%/event) was REFUTED 0-3,
   and the filter likely isn't retail-replicable.
3. **The gap distribution is symmetric, sharply peaked, fat-tailed** — ~2.5% per tail by the
   authors' own measure (2-1; measure-dependent, NOT a vs-normal comparison — that stronger
   reading was refuted 0-3). High win rate coexists with a real ~5% combined tail.
4. **Single-name evidence does not transfer from index VRP** (2-1): the Liu et al. paper itself
   flags "significant disparity between risk premia estimated from bid and ask prices, in
   contrast to the market index options."
5. **Nothing survived on structure choice or sizing** (every quantified short-side tail/return
   stat came from one conference deck and was refuted 0-3/1-2). Consequence: if the gate is
   ever revisited, the bear-sleeve caps (1% single / 3% total, defined-risk only) bind by
   default, and there is no verified basis for undefined-risk structures at all.

**What this CORRECTS.** SCR-9's framing — carried in §1.2's rationale as "earnings-jump IV is
systematically overpriced," i.e. the event gate "knowingly forgoes on-average-positive seller
EV" — **overstated the forfeit for single names**. Net of real transaction costs the forfeited
EV is approximately ZERO on the best available single-name evidence. The event gate is
therefore nearly free where this repo lives (liquid US large-cap single names): it buys tail
protection while giving up an edge the seller mostly could not have netted anyway. FRAMEWORK
§1.2's rationale text updated 2026-08-02 to cite this section; the gate's BEHAVIOR is
unchanged.

**Caveats (honest posture):** evidence base is essentially two papers; Liu et al. ends 2021
(predates 0DTE-era flow and spread compression); academic mid-price fills overstate retail
nets, which strengthens the no-edge conclusion rather than weakening it. Open questions
recorded in the run output (retail-replicable filter approximation; defined-risk EV sign;
2022+ regime generalization; large-cap-tech-specific tail frequency).

**Sources:** risk.net/journal-of-risk/7960706 (+ WSH summary); afajof.org viewp.php?n=55300
(Liu et al., AFA/SSRN); NYU Stern Johannes deck (REFUTED — retained only as the record of what
was killed).

### §4o. The B-007 12% vol-only-extrinsic line: NO external anchor exists in either direction — an INTERNAL calibration, kept deliberately (deep-research lite, 2026-08-11)

Run `wf_7442203f-280` (lite tier, 55 agents, 3-vote adversarial; prompted by a retrospective on one deep-ITM LEAP call — 51% vol-only extrinsic at entry, blocked by the gate, +149% outlier). Question: keep the flat 12%, scale by tenor/IV regime, or re-normalize. **Refresh-by: 2026-11-11.**

**Verdict: KEEP the flat 12% — as a documented INTERNAL calibration, not an evidence-backed constant.** No surveyed source states ANY extrinsic-as-percent-of-premium budget for LEAP/stock-replacement entries (absence claims 3-0, 3-0, 3-0, 3-0 across Options Playbook, The Option Premium, Wallstyardie — which has a section literally titled "Notable Absence: No Quantitative Thresholds for Extrinsic Value Management" — and Blue Collar Investor). Crucially the ALTERNATIVES died too: annualized-bleed formulations refuted 1-2 and 1-2; theta/dollar-budget framings 0-3 twice. The keep verdict rests on the absence of a verified better alternative, not positive support for 12 — say so whenever the gate is cited.

**What practitioners use instead (the two levers):**
- **Delta depth** (3-0, 3-0): credible bands span 0.70-0.80 (OptionsPlay) through 0.90-1.00 (Blue Collar Investor). The union 0.70-1.00 comfortably contains 0.86-0.87 — the depth at which one name's chain met the 12% line at IV ~51-55 while the 0.75-0.85 band ran 14-36%. Extending the strike SEARCH deeper when the band fails at moderate IV is mainstream practice, not a violation. (The 0.75-0.85 band is HER owner parameter — any extension needs her explicit yes; a rejected claim: apexvol 0.80-0.90, 0-3.)
- **IV-regime timing** (2-1, medium — single confirmed source + informal corroboration): avoid LEAP entry when IV rank sits at historical highs; enter in normal/low IV to avoid vega drag. This CONFIRMS the observed "nothing passes at IV ~73" (one name, 2026-05-04) as the gate functioning as practitioner guidance intends — the staged-share fallback IS the consensus answer at high IV, not a defect. The +149% case is an acknowledged n=1 outlier and does not overturn the vega-drag rationale.

**Tenor:** only "at least one year" is sourced (3-0); no quantitative tenor-scaling support anywhere, and both annualized formulations that would justify it were refuted. Whether the flat line implicitly TIGHTENS with tenor (extrinsic ~ sqrt(T) at constant IV/delta) is an open INTERNAL modeling question against our own chain data — not a literature question.

**Caveats (verbatim from the run):** all six surviving sources are blog-quality practitioner education; no academic/broker/institutional documentation surfaced, so the absence finding is scoped to the sample. The IV-regime finding is one confirmed source (2-1). Internal measured cases are n=2.

**Open questions:** (1) sqrt(T) tightening — internal modeling vs stored chains; (2) formal delta-search extension to ~0.87-0.90 when the band fails at moderate IV — does reduced leverage at 0.87+ still beat staged shares? (her call + modeling); (3) untouched source classes (Cboe/OCC papers, quant literature on synthetic replication cost); (4) making the IV-regime behavior an explicit auditable pre-filter (IV-rank ceiling routing to staged shares) instead of emergent.

### §4p. Per-name trailing-RV VRP as an overwrite ENTRY-TIMING gate: NOT supported — the validated signal is 12-month HV, cross-sectional, ranking-only (deep-research lite, 2026-09-04)

Run `wf_2b4d50a9-e19` (lite tier, 54 agents, 53 completed / 1 search-angle agent failed on structured output; 3 angles → 11 sources → 41 claims → top 12 verified 3-vote → **8 confirmed / 4 killed / 0 unadjudicated**; synthesis not degraded). Prompted by a short call written just after crash days aged out of the 30-day RV window ("VRP normalized" by calendar aging), after which the stock ran +14% in 20 sessions. Question: unique to that name, or structural to using VRP as the *when* for a covered call? **Refresh-by: 2026-12-04** (or immediately if a single-name time-series test of an IV-vs-forecast-RV entry rule surfaces).

**Decision served:** keep FW-1.4's per-name IV−RV30 input (`marketdata.classify_iv_regime`: ratio buckets 1.0/1.3 AND ≥3 vol-pt spread → low/normal/high → "light or no overwrite" on low) as a TIMING gate for overwrites on held stock, or demote it to ranking/sizing and change the RV estimate. Scope: covered calls + PMCC overwrites on already-held longs; CSPs and the SCR-1 cross-sectional ranker excluded (retained). Constraint: any signal must be computable from daily bars + current chain IV (no IV history on the Polygon plan).

**Verdict: the structural concern is CONFIRMED. Nothing surveyed supports a 20–30-day trailing-RV VRP as a single-name entry-timing rule; the only validated IV−RV result uses a 12-MONTH window and is a cross-sectional ranking device.** The flip is exactly what the current construction does, not a one-name quirk — but the run also found NO validated replacement timing rule, so the honest propagation is *demote and re-estimate*, not *replace with a better timer*.

- **VRP-T1 · Goyal & Saretto (JFE 2009) compute RV over the most recent TWELVE months** — 3-0 (×2, duplicates merged), conf high, primary source quoted ("RV is calculated using the standard deviation of realized daily stock returns over the most recent twelve months"). A 12-month window would still have carried the crash days on the write date; the sign flip that admitted the write is an artifact of the 30-day window, not of the signal the literature validated.
- **VRP-T2 · The signal is validated ONLY as a cross-sectional decile sort / long-short portfolio across roughly eleven hundred names per month** — 3-0 + 2-1 (dissent on framing, not method), conf high. Nowhere is a time-series threshold on one stock's own IV vs its own RV tested. Using it as a per-name binary entry gate is a practitioner extrapolation with no evidence behind it. (Restates and sharpens SCR-1.)
- **VRP-T3 · Overwrite profit comes from RICHNESS (IV above expected realized), not vol level, premium size, or regime** — 3-0, conf high (Israelov & Nielsen, FAJ 2014, Myths 4–5: "expected investment profits are generated by the option's richness, not the option's price"). Keeps an IV-vs-expected-RV measure in the framework; says nothing for a short trailing window as the RV estimate. A companion claim that AQR *rejects* regime/trend timing rules was KILLED 0-3 — the paper is silent on timing; never cite it against timing.
- **VRP-T4 · Short-window RV carries the OPPOSITE forward sign to long-window/adjusted RV** — 3-0, conf med (Qiu, Liu & Li 2023: short-term RV negatively related to subsequent returns; long-term adjusted vol positively, OOS R² ~3.4% on S&P 500 at 1–12 months). Index-level, monthly horizon — directionally supports "longer window > short window", not a single-name overwrite test.
- **VRP-T5 · GARCH-family forecasts enforce mean reversion by construction (α+β<1)** — 3-0, conf high (NYU Stern V-Lab). A forecast RV that decays toward a long-run level cannot flip sign when extreme days exit a fixed window — the mechanical property a replacement needs. Computable from daily bars alone. **Not itself timing edge.** Do NOT attribute the mean-reversion rationale to Goyal–Saretto: both such claims were killed (0-2, 0-3).
- **VRP-T6 · The tested vol-compression "squeeze" timer (Bollinger band-width minimum → trade the breakout) LOST its edge post-2001** — 3-0, conf med (Fang, Jacobsen & Qin 2014 via CXO: buy-minus-sell spread −0.07%/day across 14 indexes; significant in 1 of 14 vs 9 pre-1983). Index-level, directional, data to 2014. The "single-name vol clustering contradicts the squeeze" claim was killed 0-3 — so **no verified claim exists in either direction on whether RV20 ≪ RV250 predicts larger single-name moves**. A naive squeeze caution has no support either.
- **VRP-T7 · Q3 answered by ABSENCE** — conf low. No surviving claim documents the capped-up/exposed-down asymmetry making post-compression entries worse than unconditional on trending names, and no practitioner/academic single-name overwrite timing rule (IV percentile, IV mean reversion, IV vs forecast RV, trend filter) surfaced with out-of-sample support. The motivating episode is n=1.

**Killed register:** "Goyal–Saretto's rationale rests on vol mean reversion" (0-2); "single-stock vol autocorrelation ~0.7 makes deviations temporary" (0-3, mis-sourced); "single-name vol clustering cuts against the squeeze" (0-3, PLOS ONE source did not say it); "AQR conditions option-selling on VRP confidence and rejects regime/trend timing" (0-3, paper silent).

**Recommendation carried into the propagation (a design inference from ranking/richness evidence — NOT a validated timing rule; say so):**
1. **Demote** the per-name IV−RV30 reading from an entry-timing input to a **sizing** input. `iv_regime=low` should read "size down / lighter delta", never "no write" — no surveyed source supports a no-write rule on single names. (FW-1.4 already returns MODIFY not REJECT; the change is the RV estimate and the wording, and the overwrite lens's posture vocabulary that leans on it.)
2. **Re-estimate the RV leg** so it cannot flip by calendar aging: candidates, all bar-computable — (a) 12-month HV (the literature's construction), (b) a blended HV (e.g. 20/60/250-day weighted), (c) GARCH(1,1) fit on daily bars. Pick by the validation below, not by taste; until then label the current 30-day figure as a *recent-quiet detector*, which is what it measures.
3. **Validation path before any constant changes:** start persisting ATM IV from every scan-day chain pull now (the scan already stamps `atm_iv` per name — the series is the missing asset); after ~1 year, backtest hypothetical 30–45 DTE overwrite P&L on the held book conditioned on each VRP definition vs unconditional entry, measuring cap-loss frequency on trending names; adopt a replacement only if it beats unconditional out-of-sample. Otherwise VRP stays sizing-only.

**Caveats (verbatim from the run):** only 8 claims survived and they cluster on two primary sources (Goyal–Saretto 2009; Israelov–Nielsen 2014); Q1 well supported, Q2 rests on one secondary index-level source with data ending 2014, Q3 has no surviving positive evidence. None of the surviving sources directly tests single-name covered-call entry timing. One of the three search angles (the "practitioner and out-of-sample covered-call timing rules" agent) failed on structured output, so practitioner IV-rank/IVP timing rules (ORATS, tastytrade-style) were under-sampled — open question 3 below is partly an artifact of that failure.

**Open questions:** (1) does a 12-month-HV or GARCH VRP improve single-name overwrite outcomes vs unconditional entry, or only cross-sectional ranking? (2) single-name (not index) evidence on RV20 ≪ RV250 → larger subsequent moves, and its translation into cap-loss for covered calls on trending names; (3) any practitioner IVR/IVP overwrite timing rule with out-of-sample support, and whether an IV history can be reconstructed without a stored series; (4) should a trend filter override richness in an established uptrend (FW-1.5 already does this by posture — is that the right lever?), and how to validate it without look-ahead.

**Propagation status: PROPAGATED** — FRAMEWORK v2.10, merge commit 99734ca (build c8cc75c, 721→730 tests, fresh-context review 8 findings + 1 minor, all resolved). Shipped: `marketdata._RV_WINDOW_REGIME=252` (12-month HV as the `iv_regime` basis — a §4p design inference adopting the literature's WINDOW, not a validated timing edge), low VRP = size-down in `filter`/`regime` (never no-write), and the `iv_history.jsonl` series (rec. 3) as the validation path. The 30-day RV stays for the SCR-1 ranker, CL-9 sizing and readout, labeled a recent-quiet measure. Not shipped (unvalidated): GARCH/blended forecasts, ranker window. The SCREENER overwrite-lens posture text named above was examined and found not to read `iv_regime=low` — nothing to change there. Advice given before this propagation used the 30-day basis. **v2.11 addendum:** the SCR-1 ranker now ALSO orders on IV minus 12-month RV (`screener.screen` sort key `vrp_spread_12m`; csp/overwrite lenses order on the same key; the 30-day spread stays as a labeled recent-quiet readout; names lacking a 12-month figure are excluded with a stated reason, never silently ordered on 30 days). Basis for the move: VRP-T1/T2 — the validated cross-sectional construction IS the 12-month one — plus the main session's 2026-09-04 measurement on the live 41-name survivor set (Spearman 0.59 between bases; 8/41 positive VRP on 30-day vs 1/41 on 12-month, the one being a name with a confirmed earnings print inside the IV window; one name #2 → #35; four post-print names up 10–24 places). Still ordering-only, still no edge claim, still unvalidated as a timing signal. Merge recorded as B-032.

**Cohort reviews (not included in this template).** The first user's monthly reviews of her own closed short-call legs were recorded here; they are her trade history and were removed. Both ended in the same verdict for the framework — NO CHANGE, readout only: a month or two of closed legs validates nothing (the validation path above needs far more history). Run your own review once you have a cohort of closed legs.

---

### §4q. "IV is high in a pullback, so a pullback is the time to sell a CSP": the correlation is REAL, the timing conclusion is NOT supported — index-level house test (2026-09-06)

**House empirical test, NOT a 3-vote deep-research run** — no external claims were verified; the numbers below are a direct recomputation from public daily history, reproducible from the method stated. **Refresh-by: 2027-03-06** (or immediately once `store/scan/iv_history.jsonl` holds ≥ 6 months of per-name ATM IV, which is the single-name version of this test).

**Method.** SPX close (Cboe `SPX_History.csv`, used 1990-12-31 → 2026-09-04, 8,981 days) joined to VIX close (Cboe `VIX_History.csv`) and the Cboe PUT index (`PUT_History.csv`; daily only from 2007, so the payoff test is 2007 → 2026, 4,887 days). Pullback = trailing 20-session SPX return, bucketed < −10% ("crash", the FW-1.5 line), −10..−5%, −5..0%, 0..+5%, > +5%. IV level = VIX; IV percentile = VIX vs its trailing 252 closes (the IVP analog). Richness = VIX at entry minus realized vol over the NEXT 21 sessions (annualized, vol points). Payoff = PUT index forward 21- and 63-session return (ATM SPX put-write, T-bill collateral, monthly roll) vs SPX. Windows overlap, so "episodes" (runs separated by > 20 sessions) is the honest sample size.

**A. Pullback ↔ high IV: CONFIRMED, strongly.** corr(20d SPX return, 20d change in VIX) = −0.75; corr with VIX level −0.41; Spearman with VIX percentile −0.42. In the crash bucket (151 days / 19 episodes) the VIX percentile was > 50 on **100%** of days and > 80 on 90%; in the −10..−5% bucket (570 days / 67 episodes) > 50 on 91%, > 80 on 66%; in calm 0..+5% months > 50 on only 29%. Textbook asymmetric-volatility / leverage effect; nothing new.

**B. But the premium is LEAST rich exactly then.** Mean VIX-minus-subsequent-RV: crash **+2.3** vol pts, pullback **+1.9**, dip +4.5, up +3.8, rally +5.0. Share of days on which IV overstated the realized outcome: crash 67%, pullback 69%, vs 86–87% in every non-pullback bucket. Bad-decile richness: crash **−15.9**, pullback **−8.6**, vs −0.8 to −1.5 elsewhere. Joint split of pullback days (r20 < −5%) by VIX percentile: percentile ≥ 80 (515 days / 48 episodes) mean richness +1.4, p10 −14.3; percentile < 50 (48 days / 16 episodes — a price dip WITHOUT a vol spike) mean +4.6, p10 −4.3. The high IV a pullback produces is mostly fair compensation for higher subsequent realized vol, plus a fat left tail. Consistent with VRP-T3 (profit comes from richness, not vol level) and CL-4.

**C. Actual put-writing payoff (PUT index, 2007+).** Forward 21-session PUT return — all days: mean +0.63%, median +1.24%, 74% positive, p10 −2.75%, p10 63-day path drawdown −10.3%. Crash entries (100 days / 12 episodes): mean **+1.34%**, median +2.48%, but only **60% positive**, p10 **−9.28%**, p10 path drawdown **−21.2%**, and SPX itself returned +4.58% over the same 21 sessions (the put-write captured under a third of the rebound while wearing the tail). Pullback −10..−5% entries (354 days / 42 episodes): mean **+0.47%** — BELOW the unconditional +0.63% — 67% positive, p10 −5.11%. Pullback & VIX percentile ≥ 80: mean +0.04%, p10 −7.97%, p10 path drawdown −18.5%. Crash bucket by era: 2007–09 mean +0.37% / 51% positive / p10 −10.8%; 2010–19 +1.33% / 62% / −3.2%; 2020–26 +2.79% / 72% / −5.1% (4 episodes each — the "buy the dip with puts" result is an era effect on n=4).


**Verdict for the framework: NO CHANGE.** (i) "Pullback → high IV" is supported. (ii) "High IV → sell the CSP" is not supported as a timing rule even at index level: medians improve, means do not (moderate pullbacks are slightly worse than unconditional), and the left tail roughly triples. (iii) The existing rules already encode the correct posture — FW-1.5's −10%/20-session decline-speed HARD REJECT for new capital (CSP) sits exactly on the bucket with the worst tail (CL-10); FW-1.4 / G-011 "CSP: wait for higher IV" is about IV *percentile* on a name that is NOT falling, and the one cell in this test where richness AND payoff were best is precisely "dip without a vol spike" (16 / 8 episodes — small); §4p keeps VRP a sizing input, never a timer. (iv) **Transfer caveat is the whole game for her book**: this is ATM SPX monthly puts — not 20–30-delta 30–45 DTE single-name CSPs, where the pullback IV is a jump-risk quote (CSP-7), skew steepens (FW-7.4, untested), and CSP-6 transfer is still undemonstrated. The single-name test cannot be run yet: `iv_history.jsonl` holds one scan day (2026-09-04).

**Open questions:** (1) the same conditional test on OTM (20–30Δ) put-write series — Cboe has none public at that delta; (2) the single-name replay once `iv_history.jsonl` accumulates; (3) whether "dip without vol spike" survives on more episodes or is noise (n=8 in the payoff test); (4) Malkiel–Rinaudo–Saha (2018, VIX-conditioned option writing, in the §8 source list) was never claim-extracted — a lite run could adjudicate whether a VIX-LEVEL entry rule (not a pullback rule) has out-of-sample support.

**Propagation status: none proposed** — no constant moves; the finding is a readout that the current gates are on the right side of the data.

### §4r. IV-LEVEL entry rule for CSPs (Malkiel–Rinaudo–Saha 2018 and its cousins): direction supported IN-SAMPLE at index level, NO out-of-sample gate evidence, NO single-name evidence — G-011 IVP stays ADVISORY (deep-research lite, 2026-09-06)

Run `wf_2ae11dea-97c` (lite tier, 53 agents, 53 completed / 0 failed; 3 angles → 10 sources → 41 claims → 12 verified 3-vote → **10 confirmed / 2 killed / 0 unadjudicated**; synthesis not degraded). The follow-on to §4q: the pullback rule failed, so does an IV-**level** rule (the thing G-011's IVP floors gesture at) have out-of-sample support that would justify promoting IVP from advisory to a CSP gate? **Refresh-by: 2027-03-06** (or immediately if the Malkiel full text is obtained, or a post-2012-only VIX-decile VRP sort surfaces).

**Decision served:** promote the G-011 IVP floors (50 general / 66 semis, advisory, LOW confidence) to a hard CSP entry gate, or keep them advisory. **Verdict: KEEP ADVISORY.** The in-sample direction is consistent across three independent index-level sorts, but nothing tests a threshold entry rule out of sample, the premium base has collapsed post-2012, and there is zero single-name evidence.

- **VIX-1 · What Malkiel, Rinaudo & Saha (2018, J. Derivatives 26(2), SSRN 3228589) actually claims** — 3-0 (existence/finding) + 2-1 (mechanism), conf med. Abstract verbatim: the IV-minus-realized premium "is higher at elevated levels of implied volatility (as represented by the VIX index level)"; a "simple conditional strategy in which one sells options at elevated levels of the VIX", 1990–2018, "outperforms both the market and continuous option-selling strategies on an absolute and risk-adjusted basis." The conditioning variable is **VIX level** — not a pullback, not explicitly a percentile. **Full text NOT reached** (abstract via Semantic Scholar + SSRN/JoD listings): threshold, puts-vs-calls, moneyness, tenor, collateral, Sharpe/drawdown deltas, cost treatment and any holdout are all UNRESOLVED. A single continuous 1990–2018 window → presume in-sample.
- **VIX-2 · Independent in-sample sorts corroborate the direction** — 3-0 ×3, conf high, both primary PDFs read. AQR / Israelov–Nielsen, "Still Not Cheap" (JPM Summer 2015), Exhibit 6, VIX deciles Jan-2-1990→Jun-30-2014, one-day-lagged: ex-post VRP 2.5% (lowest) → 4.7% (decile 9) → 4.1% (highest), 3.4% average, **non-monotonic** (decile 5 = 4.3% beats 6–8). Exhibit 8, delta-hedged LONG 5% OTM one-month puts Mar-1996→Jun-2014: −1.0% (lowest decile) → −3.8% (highest), i.e. seller compensation rises with VIX. Bondarenko / Cboe (2019) Exhibit 31, PUT-index monthly returns by VIX quintile Jan-1990→Dec-2018: ~0.6%/mo (Q1) → ~1.1%/mo (Q5), with the author's own warning that Q5 "also includes some months with very negative returns" (the §4q tail, seen from the other side). **All descriptive full-sample sorts; none is an out-of-sample test of an entry rule.**
- **VIX-3 · The premium base the rule harvests has collapsed post-2012** — 3-0 (three claims merged), conf high (Dew-Becker & Giglio, Chicago Fed WP 2025-17, draft 2026-06-02, sample 1987:08–2025:08, break Aug-2012, N=301 pre / 156 post). Pre-2012 the VIX averaged ~3 pts above subsequent realized vol; since, "the average of the VIX has nearly converged to that of realized volatility". Post-2012, 95% OTM puts, ATM straddles (hedged and not) and a VIX²/variance series show no statistically or economically significant negative returns or CAPM alphas. The authors state all results are unconditional — this is NOT evidence against a conditional premium, but 60–75% of every supporting window above is pre-2012, so historical improvements overstate today's harvest. Working paper, not yet peer-reviewed; corroborated by Bates 2022 and Heston–Todorov 2023.
- **VIX-4 · The only post-2012 conditional test found sizes the OPPOSITE way** — 3-0 (mechanism), conf high (Wysocki 2025, arXiv 2508.16598, SPX/SPXW only). Its "VIX-Rank" rule is a continuous scalar, size = base × (1 − VIX percentile rank over a lookback), so size SHRINKS as VIX percentile rises — high IV treated as risk, not opportunity — and it is never a gate. Its 2024 out-of-sample comparison vs the PUT index was killed 1-2 (below), so no OOS conclusion either way.
- **VIX-5 · Single-name transfer: ABSENCE** — conf low (lite scope). Every surviving source is SPX/VIX. No academic or dataset-backed practitioner test of a per-name IVP / IV-rank threshold for cash-secured puts net of costs surfaced. Unanswered, not answered negatively. Same posture as CSP-6.
- **VIX-6 · Scoping note** — 3-0. The Cboe/Wilshire 2019 benchmark report (already in §8) contains NO VIX-conditioning rule; every index it covers writes on a fixed monthly calendar. Never cite it as a replication of VIX-conditioned writing.

**Killed register (1-2 each; the run's synthesis mislabelled these "unadjudicated" — under the §2 rule two refutes kill, so treat as killed, never as refuted-with-confidence):** the strategy-by-strategy pre/post-2012 CAPM-alpha SIGN detail attributed to Dew-Becker & Giglio (1-2); "Wysocki's best VIX-Rank configuration (IR 2.44) underperformed the PUT index (IR 2.75) out of sample in 2024" (1-2).

**What this means for the framework (no propagation proposed):** (i) G-011's IVP floors keep their "advisory, LOW confidence" label — the direction (higher IV level → larger ex-post premium at index level) now has three in-sample corroborations instead of practitioner convention, which is worth exactly a note in the G-011 row of §5a, not a promotion; (ii) the §4q tail result and Bondarenko's Q5 warning are the same fact — high-IV entries improve the mean and worsen the tail, which argues for IVP as a **sizing** input (what FW-1.4 already does) rather than a go/no-go; (iii) the single-name gate she would actually use has no evidence in either direction, and the per-name series (`store/scan/iv_history.jsonl`) remains the only path to one.

**Open questions:** (1) Malkiel full text — threshold, structure, costs, any subsample robustness; (2) does the AQR VIX-decile gradient survive on a post-Aug-2012-only sample; (3) any ORATS/OptionMetrics-based single-name IVP threshold test for put-writing net of costs; (4) Wysocki's scalar inverted (size UP with VIX percentile) out of sample, beyond one year.

**Caveats (from the run):** Malkiel verified at abstract level only; all support is in-sample descriptive sorting with a non-monotonic gradient; Dew-Becker & Giglio is a working paper; one search angle (single-name / practitioner backtests) returned only index-level sources, so the absence finding is scoped to a lite sample.

### §4s. Multi-leg INCOME families for a defined-risk retail seller — iron condor (index ETF, CNDR constants) is the only family with large-sample backing; verticals inherit by construction; collars are a hedge overlay; floored straddles/strangles keep their tail; calendars have NO surviving evidence (deep-research deep tier, 2026-09-07)

Run `wf_d5a1f1c3-70f` (deep tier, 104 agents, 104 completed / 0 failed; 5 angles → 20 sources → 84 claims → 25 verified 3-vote → **19 confirmed / 6 killed / 0 unadjudicated**; synthesis not degraded). Question: which multi-leg families (spreads, iron condors, straddles, strangles, calendars / double calendars, collars, delta-neutral structures) support month-after-month income whether the market goes down or up. **Refresh-by: 2027-03-07**, or immediately if a single-name (OptionMetrics/ORATS-class) net-of-cost condor or calendar study surfaces.

**Decision served:** which multi-leg income family earns the first new screening lens (G-027 recurrence), and which entry/management constants are evidence-backed versus author-guessed. **Verdict: the index-ETF iron condor, built on the Cboe CNDR constants, is the only family with benchmark-level backing; everything else is either a lower-rank half-structure (vertical), a hedge overlay rather than direction-neutral income (collar), already-refuted short premium wearing a floor (iron butterfly / strangle wrap), or evidence-free (calendar / double calendar).** No FRAMEWORK constant changes in this pass; the constants below are recorded for the G-027 build IF she approves it, and every one is index-level and gross of costs.

**Ranking (ST-0, derived from all 25 verdicts, conf MEDIUM — gross-of-cost, index-level only):** (1) index-ETF iron condor, CNDR-style; (2) vertical credit spread — no direct evidence, ranked as one wing of the condor; (3) collar / zero-cost collar on stock already held — well documented, regime-dependent, an overlay; (4) short straddle/strangle even when wrapped defined-risk — negative net of costs, tail not neutralised by the floor; (5) calendar / double calendar — nothing survived.

- **ST-1 · CNDR is a fully specified defined-risk monthly structure** — 3-0, conf high (Cboe Insights BFLY/CNDR post + CNDR methodology PDF). Sell monthly OTM SPX put and call at ~**0.20 delta**, buy protective put and call at ~**0.05 delta**, AM-settled, rolled monthly (~30 DTE cycle), **held to expiration with no adjustments**. These are the ONLY condor constants with benchmark backing; a 16-delta short, a 45-DTE entry, or an IV-rank entry gate would be author-guessed.
- **ST-2 · Index condor = lowest vol and smallest drawdown of Cboe's option-selling benchmarks** — four claims merged (3-0, 2-1, 3-0, 2-1), conf high. Annualised std dev **7.23%** mid-1986→end-2015 (lowest of six; PUT 10.16%); **10 months worse than −6%** vs 15 for the S&P 500 (BFLY 2) Jul-1986→Dec-2015; max drawdown **−13.7%** 2006–2019 vs PUT −32.7% / BXM −35.8% / S&P −51.0%; worst month-end drawdown **19%** over the 35-year lookback vs BFLY 47.1% / S&P 51%. BFLY's few loss months coexist with a 47% drawdown — the iron-BUTTERFLY's narrow zone produces rare, very large losses. Sources: Black & Szado 2016 (Cboe-commissioned), Cboe benchmarks fact sheet.
- **ST-3 · Every Cboe benchmark figure is back-tested, pre-tax and EXCLUDES transaction costs** — 3-0, conf high (Cboe's standing disclosure; Cboe is the self-interested licensor). None of ST-2 is net-of-cost retail evidence.
- **ST-4 · Costs erode index premium selling hard, worst exactly where condor wings sit** — two claims 2-1, conf med (Santa-Clara & Saretto 2009, J. Financial Markets, OptionMetrics SPX). Volume-weighted round-trip bid/ask ≈ **10.3% of premium (calls) / 10.7% (puts)** at market; near-dated ATM ~7% vs 2.2–3.7% far-dated; a **near-dated 5%-OTM call costs 17.4% round-trip** vs 2.7% far-dated, rising further OTM; short-put mean returns fall 4–6.9% after costs; the near-maturity short strangle's Sharpe turns NEGATIVE once margin calls are included. A four-leg condor pays that spread twice as often as a two-leg vertical.
- **ST-5 · A defined-risk floor does NOT fix short premium's tail** — 3-0 ×2, conf high (Dorries, Korn & Power, Göttingen/Laval WP Aug-2021, S&P 500 1996–2020, real Cboe margin + effective spreads). Butterfly (floored straddle) and condor-strangle (floored strangle) improved skew/kurtosis but were "not effective in reducing downside risk" under equal- and maximum-exposure sizing, hit hard in 2008 and Mar-2020; the unfloored max-exposure strangle went BANKRUPT in Mar-2020. With §4m (Liu et al.) and Coval–Shumway this closes the delta-neutral question: wrapping changes per-trade max loss by construction, not portfolio tail outcomes; no evidence that delta-neutral rebalancing changes the verdict; no single-name evidence either way.
- **ST-6 · Collar benchmark constants** — three claims 3-0, conf high. CLL: S&P stock + **quarterly** put at 95% + **monthly** call at 110%. CLLZ: monthly 2.5–5% OTM put SPREAD financed by a monthly OTM call whose bid equals the put-spread cost (true zero-cost). Szado–Schneeweis QQQ passive collar: 2% OTM **6-month** put + 2% OTM 1-month call, puts at ask / calls at bid. In every documented collar the monthly-income leg is the short call only.
- **ST-7 · Collars cut risk, not risk-adjusted return, on the index** — four claims 3-0, conf high (Cboe PPUT/CLL/CLLZ post; Israelov & Klein, J. Alt. Investments 2016, Exhibits 2/6/7). CLL and PPUT beta < 0.75 with lower vol and shallower drawdowns Jun-1986→Jun-2021; but CLL Sharpe **0.30 vs 0.47** for the S&P Jul-1986→Dec-2014, **−1.3%/yr alpha** (3.2% excess earned vs 4.5% predicted by beta), the put costs ~1.6%/yr in VRP and the short call recovers **< 40%** (~0.6%/yr) of it. AQR's conclusion: simply reduce equity exposure instead. This makes the earlier BXM-vs-collar kill moot in the direction that matters — the collar underperforms the unhedged index on Sharpe. For the advisor: a call-financed collar is a hedging overlay on stock already held (FW-5.5 territory), not a direction-neutral income source.
- **ST-8 · The QQQ collar's value is regime-dependent** — three claims 3-0, conf high (Szado & Schneeweis CISDM update, net of bid/ask, Apr-1999→Sep-2010). Full period: QQQ −0.29%/yr → **+9.56%**, vol 29.6% → 10.7%, max DD −81.1% → −17.6%; credit crisis −1.0% → +3.8%; but the **steady bull Oct-2002→Sep-2007: collar 5.2% vs QQQ 20.4%**, negative information ratio, −0.26%/month Leland alpha. The only net-of-cost, tech-heavy-ETF result in the set, and the headline is dominated by two bear markets the authors flag as favourable by construction. Strongest evidence that a collar is a BEAR-SLEEVE tool, which conflicts with a direction-neutral monthly-income objective.
- **ST-9 · Calendars / double calendars: ABSENCE** — conf low. Both claims that would have supported a term-structure harvest (downward-sloping unconditional VRP term structure; crash-time jump repricing concentrated at the front) were refuted **0-3**; nothing on retail bid/ask across two expiries, vega-move loss profiles, or pre-earnings calendars survived. The only indirect input is ST-4: the short FRONT-month leg carries the heaviest spread cost. Any calendar constant (DTE pairing, strike, IV-term gate) would be entirely author-guessed.
- **ST-10 · "45 DTE in / 50% of credit out / manage at 21 DTE" has NO surviving backing** — conf low. The one claim addressing it (SteadyOptions SPX strangle backtest 2001–2020: managed 4.44% CAGR / Sharpe 0.52 vs hold-to-near-expiry 5.46% / 0.67) was PRACTITIONER-only and refuted 1-2. The only backed management rule is CNDR's hold-to-expiration. RISK-LEVELS' 50–60%-of-credit exit and her BE-only 30–40% ([[be-spread-params]]) stay what they already were: owner/house rules, labelled as such.
- **ST-11 · Retail multi-leg effective spreads: GAP** — conf low. No evidence survived on complex-order fill costs or PFOF venue costs (the "PFOF venues cheaper net of fees" claim refuted 1-2). The only quantified spread evidence is single-leg SPX market-order round-trips (ST-4). This supports the G-027 design constraint directly: the lens outputs structure + strikes + DTE, labels any credit ESTIMATE, and prefers the most liquid index ETFs and the fewest legs when the spread cannot be observed.

**Killed register (§2 rule — two refutes kill):** BXMD/PUT "highest returns of the six" magnitude claim (1-2); "OTM strangle less downside than ATM straddle after equalising gamma" (0-3 — strangle returns are MORE left-skewed/leptokurtic); downward-sloping unconditional VRP term structure (0-3); front-concentrated crash-time jump repricing (0-3); PFOF venues cheaper net of fees (1-2); managed-vs-held strangle backtest (1-2, practitioner).

**What this means for the framework (no propagation in this pass):** (i) G-027's build target, if she approves it, is an **index-ETF iron condor / vertical view** carrying CNDR's constants as the ONLY backed defaults — 0.20Δ short / 0.05Δ long wings, monthly ~30 DTE, hold-to-expiry — with single-name use labelled EXTRAPOLATION (every surviving figure is SPX/QQQ) and the Level-3 caps (per-trade, per-week and open-count limits, RISK-LEVELS) cutting size; (ii) the credit is never quoted as fillable (ST-4/ST-11, the G-027 blocker stands); (iii) a profit-take or 21-DTE rule ships only as a labelled house convention (ST-10); (iv) calendars stay PARKED with no constants (ST-9); (v) collars are folded into the FW-5.5 / overwrite-lens posture conversation, not a lens (ST-7/ST-8); (vi) delta-neutral naked strangles/straddles stay out below L5 (RISK-LEVELS) and their defined-risk wrap inherits ST-5's tail warning — the condor is the L3-legal expression and it does not neutralise the tail. Cross-refs: §4m (single-name straddle selling), §4a GATE-2 liquidity, HLD-4 demotion (index→single-name transfer is a category error), `research/2026-07-28-bear-sleeve-entry-rules.md` (collars excluded from the bear sleeve as FW-5.5 management). **Propagated v2.12 / B-034: FW-7.16 `spread_lens` ships item (i) as a VIEW carrying exactly the ST-1 constants (`screener._CNDR_SHORT_DELTA=0.20`, `_CNDR_WING_DELTA=0.05`, `_CNDR_DTE_TARGET=30`; §5a rows), (ii) as a labelled BSM estimate that is never a quote, (iii) as a labelled house-convention line; (iv) G-037 and (v) G-038 stay parked; (vi) unchanged.**

**Open questions:** (1) any large-sample single-name (tech, high-IV) condor/vertical study net of effective spreads, and whether the index condor edge survives earnings-jump risk; (2) realised effective spread on 4-leg complex orders for Robinhood/PFOF-routed retail flow on SPY/QQQ/IWM vs the sum of single-leg NBBO half-spreads; (3) any out-of-sample test of 50%-of-credit / 21-DTE management for DEFINED-risk condors; (4) any dataset-backed calendar/double-calendar result conditioned on term-structure slope or IV level, and the vega drawdown when front IV spikes.

**Caveats (from the run):** every surviving performance figure is index-level (SPX, S&P 500, QQQ) — extending the ranking to single-name semis is extrapolation; Cboe figures are gross of costs from the self-interested licensor and Black & Szado was Cboe-commissioned; the net-of-cost sources are Santa-Clara & Saretto (2009 quote data, split votes), Dorries/Korn/Power (working paper) and Szado–Schneeweis (ends Sep-2010); Feb-2018 and 2022 are not isolated by any source; drawdowns are month-end sampled; the "win rate vs average loss" and "cash-account buying-power efficiency" scorecard items were NOT answered by any surviving claim; spread levels from 2009 predate zero-commission retail.

**Sources (accessed 2026-09-07):** Cboe benchmarks fact sheet — https://cdn.cboe.com/resources/indices/documents/benchmarks-fact-sheet.pdf · Black & Szado 2016 (Cboe) — https://s202.q4cdn.com/174824971/files/doc_news/2016/02/study-analyzes-performance-of-cboe-spx-options-selling-indexes-pdf1691637391968.pdf · Cboe Insights BFLY/CNDR — https://www.cboe.com/insights/posts/benchmark-indices-series-volatility-management-with-cboes-bfly-and-cndr-indices · Cboe Insights PPUT/CLL/CLLZ — https://www.cboe.com/insights/posts/benchmark-indices-series-hedging-downside-exposure-with-pput-cll-and-cllz-indices · Santa-Clara & Saretto 2009 — https://www.anderson.ucla.edu/documents/areas/fac/finance/santa_clara_option.pdf · Dorries, Korn & Power 2021 — https://www.fernuni-hagen.de/bwlbuf/docs/how_to_harvest_variance_risk_premiums_for_the_long-term_investor_.pdf · Israelov & Klein (AQR) 2016 — https://www.aqr.com/-/media/AQR/Documents/Journal-Articles/Risk-and-Return.pdf · Szado & Schneeweis CISDM QQQ collar — https://www.optionseducation.org/getmedia/6a92e02a-8dec-4779-a276-44c1b319fb84/cisdm-qqqactive-full.pdf · SteadyOptions (practitioner, refuted) — https://steadyoptions.com/articles/does-%E2%80%9Cmanaging-winners%E2%80%9D-add-value-to-short-strangles-r618/

### §4t. Core-LEAP ENTRY TIMING — distance-from-high / pullback entry leg and support-break exits: NO evidence for a pullback leg; the equity record points the other way; nothing at option level (lite run, 2026-10-05)

Run `wf_f94e9349-55d` (lite tier, 53 agents, 53 completed / 0 failed; 3 angles → 10 sources → 33 claims → 12 verified 3-vote → **3 confirmed / 9 killed / 0 unadjudicated**; **synthesis DEGRADED** — report reconstructed by the advisor from the verified layer, every line below traces to a vote). Prompted by a review of past LEAP entries (most bought within ~2% of the prior 90-day high or into a weakening name; the one pullback entry the one winner) and the G-043 deliberation (verdicts PARK / REJECT / PARK). Decision served: add a numeric pullback / distance-from-high leg to the core-LEAP checklist (RISK-LEVELS.md)? Make a fired written invalidation a hard exit? **Refresh-by: 2027-01-05** (or immediately if an option-level study of deep-ITM long-call entry timing or of support-break exits on long-dated calls surfaces).

**Confirmed (3):**
- **LT-1 (2-1, medium, primary):** George & Hwang (2004, *J. Finance* 59(5), Table I): the 30% of stocks CLOSEST to their 52-week high outperform the 30% FARTHEST from it by 0.45%/month (t=2.00), July 1963–Dec 2001 (1.51% vs 1.06%/month). The verifier cross-checked an out-of-sample practitioner re-test across nine universes 1988–2025 (positive, t 2.2–6.0) and Gray & Vogel 2016 / Baltussen et al. 2025 replications. **This is the opposite ranking a pullback-entry rule would favour.** Caveat carried: t=2.00 is marginal; equity-level, not option-level.
- **LT-2 (2-1, high, primary):** Fosset, Bouchaud & Benzaquen (arXiv 1907.00212, *Quant. Finance*): out-of-sample, the trend edge from past-N-week returns REVERSES for lookbacks beyond ~1 year, recovers near 4 years — damped oscillation between momentum and reversal regimes as a function of lookback. Single-index (DJIA 1896–2015) test. **Any "N-day high" lookback is therefore regime-dependent: no single N is supported, and a 1-year-plus lookback sits in the reversal zone.**
- **LT-3 (3-0, high, secondary):** Byun & Jeon (2023, *Financial Analysts Journal*, "Momentum Crashes and the 52-Week High"): momentum crashes are partly explained by speculative build-up in stocks trading FAR BELOW their 52-week high. **Distance below the high is linked to crash/drawdown risk, not to entry safety.**

**Killed (9, all 0-3 or 1-2):** every killed claim was an OVER-GENERALISATION of the same sources, not a contradiction of them — "nearness to the high dominates past returns as a predictor" (0-3: stated as an unqualified universal), "no long-run reversal penalty" (0-3: contradicted by later work, e.g. Du 2008), the international-profitability and transaction-cost claims from Liu/Liu/Ma 2011 (0-3: abstract-level, over-stated), the Li & Yu 2012 aggregate-market claims (1-2), the Pacific-Basin industry claim (1-2), and the Fosset short-lookback-autocorrelation decomposition (1-2). None of the kills rescues the pullback thesis; they trim how far LT-1 may be generalised.

**What the run did NOT find (the honest half):** zero claims survived — or were even extractable — on (a) option-LEVEL outcomes of deep-ITM long-call entries by distance from the high, (b) any supported distance or lookback threshold, or (c) the companion question, whether a close-based support-break exit on a held deep-ITM LEAP beats hold-to-thesis-change net of whipsaw. Two practitioner LEAP pages were fetched (theoptionpremium, strasmore) and produced no verifiable timing claim. §4h's 0-3 kill of "stop-loss beats buy-and-hold in equities" stands as the only prior on exits.

**Decision read-out (advisor, from the votes above):**
1. **Pullback / distance-from-high entry leg (G-043 i): stays PARKED, now with evidence AGAINST rather than merely absent.** At equity level the near-high cohort outperforms (LT-1), distance-below-high co-moves with crash risk (LT-3), and the lookback itself is regime-dependent (LT-2). A rule written off that small sample would encode a coin-flip (the deliberation's finding: the worst loser was 7% off its high) against the literature's direction. No threshold ships. The checklist's EXISTING "price at/near defined support" leg, now stated PASS / FAIL / UNADDRESSED on every run (QF-046), is the whole entry-timing answer on file.
2. **Hard exit on a fired written invalidation (G-043 ii): REJECT stands; the question is OPEN DEBT at option level** (§6). QF-047's convention (one re-anchor, then the exit conversation; every fire ends in a recorded ruling) is a process rule, not an evidence claim.
3. **Lens join (G-043 iii): unchanged** — no supported lookback surfaced to attach.

**Provenance:** LT-1 → no constant (read-out only); LT-2 → cautions any future N-day-high lookback; LT-3 → read-out caveat on `leap_lens` candidates far below their highs (no code). Sources: bauer.uh.edu/tgeorge/papers/gh4-paper.pdf; arxiv.org/pdf/1907.00212; researchgate.net/publication/369779316; ideas.repec.org (jimfin 2011, jfinec 2012, pacfin 2015 — abstract-level); sciencedirect S2214635024000418, S1057521918300747 (no surviving claims).

### §4u. Drawdown-regime strategy evidence — writing is a CUSHION not protection; post-spike premium is better in the MID-VIX band; no stop threshold exists (deep-research, 2026-10-30 → no constant changed; readout and sizing inputs only)

104-agent deep run `wf_ee03d294-cf4` (5 angles → 20 sources → 92 claims → 25 verified 3-vote: 22 confirmed / 3 killed / 0 unadjudicated; report `research/2026-10-30-drawdown-strategy-evidence.md`, Refresh-by 2027-01-29). Question: what the record says about covered-call overwriting, cash-secured puts, ITM-put management, LEAPs, collars, post-spike vol selling and crash-regime rules, for a retail book in a tech-led drawdown. Companion regime read: `research/2026-10-30-market-regime-read.md` (`wf_cefcff03-b89`).

- **DR-1 · Systematic writing cushions a drawdown; it does not protect against one** — 3-0 ×4 (one 2-1), conf high. Cboe PUT/BXM/BXMD/CMBO, Jun-1986–Dec-2018: about a third less volatility than the S&P, max drawdown −33% to −43% vs −51%, but still a third of capital lost in 2008 and 20–40 months to recover (Bondarenko 2019; Wilshire/Cboe 2019). Index-level, Cboe-sponsored, gross of costs, ends 2018 (2020 and 2022 absent).
- **DR-2 · The cushion is regime-dependent and its price is a capped rebound** — 3-0 ×2 (one 2-1), conf med. In defined down regimes the writing indices beat the S&P by ~3–11 annualized points; in every bull regime they matched or lagged (BXMD 14.9% vs 18.8%, Mar-2009–Jan-2018). PUT down-market beta 0.75 vs up-market beta 0.34, monthly skew −2.09. An ITM short put carries a delta above the ATM assumption, so its realized down-beta exceeds 0.75 (extrapolation).
- **DR-3 · Selling premium after a VIX spike pays more on average but NOT risk-adjusted; the left tail persists** — 3-0 ×4, conf med. PUT monthly returns rise with starting VIX (1990–2018 quintiles ~0.6% → 1.1%) yet the top quintile holds some of the worst months; a 2018–2025 SPX 0DTE short-put study (single-author preprint, no 2008-style stress) finds walk-forward Sharpe peaking in the MID-VIX band, with high-VIX days 0.29–2.77 vs 3.59–4.48. Consistent with §4q (pullback-IV timing not supported) and §4r.
- **DR-4 · Term-structure slope is a risk-premium signal, not a VIX forecast; short-dated implied-vol premia FALL while the market falls and turn positive 2–3 months after a shock** — 3-0 ×4, conf med (Johnson JFQA 2017, 1996–2013, gross of frictions; Van Tassel / term-premium papers 1996–2020). Realized-variance premia rise in crises, implied-vol premia do not rise contemporaneously.
- **DR-5 · Elevated VVIX = expensive hedges with low subsequent returns** — 3-0 ×2, conf LOW (one paper, May-2006–Jan-2012): a one-sd VVIX rise → OTM SPX put next-day returns −1.3 to −2.2%, persisting 3–4 weeks. Argues against buying protective puts or collar legs INTO a vol-of-vol spike.
- **DR-6 · Short-vol carry is small regular gains against a rare devastating spike; no VIX / drawdown / breadth stop threshold exists in the literature** — 3-0 ×2, conf LOW. The defensible rules are qualitative: size for the tail, partial coverage, treat averages as understating the cost of selling into a continuing decline.
- **DR-7 · A passive collar on concentrated tech cuts the crash (QQQ 1999–2010: max DD −81% → −18%) and reverses in rallies (2009–10 recovery 11.4% vs 28.7%)** — 3-0 ×2, conf LOW (one OIC study). The short call financing the put is what caps the rebound — the same mechanism as DR-2.

**Killed (kept visible):** "BXMD/PUT/CMBO had higher Sortino/Sharpe than five comparison indices" (1-2, no ratios in the text); "a single slope measure captures nearly all term-structure information" (1-2); the "realized vs implied premia behave differently" headline as originally extracted (0-3 on wording; the corrected form is DR-4).

**What the run did NOT find (the honest half):** nothing survived on (a) single-name ITM short-put management — roll down-and-out vs accept assignment vs close; (b) LEAP / stock-replacement calls in drawdowns — hold vs convert to a vertical or collar, IV-crush and theta arithmetic; (c) re-write timing after a selloff, strike choice beyond BXM-vs-BXMD, partial vs full coverage; (d) single-name tech at retail size; (e) iron condors / credit spreads as the defined-risk alternative (unchanged from §4s); (f) options-flow / "whale" activity (outside the computed scope). These stay practitioner judgment and §6 debt.

**Decision read-out (advisor, from the votes above):**
1. **No constant changes.** DR-1/DR-2 confirm FW-1.5's size-down posture, FW-2.6 partial coverage and the FW-8.6 finding (7/28) that hedges have no demonstrated edge and turnover is the cost.
2. **Readout-only inputs added (no gate, no size rule):** at a fresh overwrite / CSP proposal in a drawdown, state (i) the VIX band — mid band is where the evidence puts the risk-adjusted edge, a high band is a size-DOWN reading, never a size-up (DR-3); (ii) that short-dated IV premia are depressed while the tape falls, so the 8.0% rent floor is the binding check on a post-drop write, not the IV level (DR-4); (iii) that buying protection into a VVIX spike is paying the premium sellers collect (DR-5) — written invalidations, not purchased puts, remain the loss tool.
3. **Open debt (§6):** single-name ITM-put management outcomes; LEAP conversion arithmetic in drawdowns; a 2020/2022-inclusive writing-index update.

**Provenance:** DR-1..DR-7 → no constant; readout lines only — ADOPTED as QF-059 into SKILL.md Workflow 2 step 6 (readout, no threshold).

### §4v. Re-writing covered calls after a selloff / into a rebound — NO timing, strike or coverage rule is evidence-backed; the cost and the mechanism are (deep-research, 2026-11-23 → no constant changed; G-052 stays parked)

102-agent deep run `wf_4f3217ed-31c` (5 angles → 18 sources → 78 claims → 25 verified 3-vote: 21 confirmed / 4 killed / 0 unadjudicated; report `research/2026-11-23-rewrite-after-selloff-evidence.md`, Refresh-by 2027-02-23). Question (prompted by the covered-call gate rejecting on a sharp rebound day after a selloff): can the framework carry an evidence-backed rule for when and how to resume call-writing after a sharp selloff. One question only — §4u's run asked seven and found nothing on this one.

- **RW-1 · Timing: NO EVIDENCE** — 3-0 ×4, 2-1 ×1, conf med. No source reached conditions overwriting on trailing return, drawdown depth, days since a crash or a rebound day, or tests suspending / resuming writing against always-on writing. No source tests any numeric threshold. An absence across what the run reached, not proof no study exists.
- **RW-2 · The index-level rebound cost is large** — 3-0 ×3, conf high. S&P 500 buy-writes vs the index total return: BXM (ATM) 2020 −2.8% vs +18.4% (21.2 points behind), 2023 11.8% vs 26.3%, 2019 15.7% vs 31.5%; BXMD (30-delta) 2020 6.2%, 2023 19.8%, 2019 23.0%; Mar-2009–Jan-2018 BXMD 14.9% vs 18.8% annualized. Cboe factsheets + Wilshire 2019; gross, back-tested, calendar-year or regime figures — not the weeks after a crash.
- **RW-3 · The cushion was real but modest; 30-delta index recovery was not slower in 2008–09** — 2-1 / 3-0, conf med. BXMD −34.2% vs −41.4% (Nov-2007–Feb-2009 regime), max drawdown recovered Jan-2011 vs Mar-2012; 2022 BXM −11.4% / BXMD −16.1% vs −18.1%; 2018 no cushion.
- **RW-4 · Strike distance: one coarse comparison; partial coverage: nothing** — 3-0 ×4, conf med. The 30-delta index trailed the S&P by 12.2 / 6.5 / 8.5 points in 2020 / 2023 / 2019 against 21.2 / 14.5 / 15.8 for ATM, and cushioned 2.0 vs 6.7 points in 2022 — the run's arithmetic on verified figures, not a test either source reports. No evidence on 2% / 5% OTM or 10-delta writing in recoveries, and none on partial overwriting in any regime.
- **RW-5 · A covered call embeds an uncompensated short-term reversal bet** — 3-0 ×3, 2-1 ×1, conf med. Israelov–Nielsen (FAJ 2015; Journal of Risk 2017): S&P 500 ATM covered call = 3.2% equity premium + 1.9% volatility premium + 0.6% equity timing a year, risk shares ~65% / 7% / 28%; the timing return was statistically insignificant in all eleven indexes studied. Gains when moves reverse, loses when they continue. Unconditional; never tested in post-crash states; AQR authors.
- **RW-6 · Writing is paid only when implied exceeds subsequently realized volatility** — 3-0 ×2, 2-1 ×1, conf high on the principle. With implied = realized the covered call earns only the delta-scaled equity premium (Israelov–Nielsen FAJ 2014); S&P 500 volatility premium positive 88% of the time, 3.4% a year, 1986–2014, and it "suffered" in fall 2008 and Oct-1987. Consistent in principle with FW-1.5's implied-vs-realized condition; not tested post-selloff; no normalisation horizon, IV-crush speed or post-rebound richness in any source.
- **RW-7 · Single stocks: thin and off-target** — 3-0 ×5, 2-1 ×1, conf med. Long one-month single-stock calls in the top trailing-realized-vol quintile earned 0.9% a month vs 14.7% in the bottom (Hu, working paper, 1996–2013, gross) — that writers kept more is an inference. Optionable stocks showed no meaningful two-day reversal after 10%+ one-day declines (Choi–Jayaraman, 1996–2004). Extreme one-day moves on public firm-specific news tend to CONTINUE, moves without news to reverse, reversals larger in smaller / less institutionally held firms (Dyl–Yuksel–Zaynutdinova, JBR 2019, 1986–2015). No source studies extreme one-day gains after a crash or the single-stock volatility premium after a stock-specific decline.

**Killed (kept visible):** "results are index-only and may not carry to single stocks" as an author statement (0-3); "systematic variance risk priced negatively, idiosyncratic variance shocks positively" (1-2); "S&P regained its peak by 2020-08-07 with BXM still ~13% below; largest gap in index history" (0-3 — the 21.2-point full-year gap itself is verified in RW-2); "QYLD 15.12% vs QQQ 32.59% in the Apr–Jun 2025 rebound" (1-2).

**Decision read-out (advisor, from the votes above):**
1. **No constant, threshold or gate changes.** A re-write timing / strike / coverage rule cannot be authored from this record. BACKLOG G-052 stays PARKED; its missing evidence is now the four §6 questions.
2. **The existing gate is pointed the right way (no number added).** RW-6 is the principle behind FW-1.5's implied-vs-realized condition on a held-stock write in a crash-speed name; RW-5 and RW-7 are why a news-driven rebound is not a moment to assume the move fades.
3. **Readout-only material — ADOPTED as QF-066 into SKILL.md Workflow 2 step 6 (readout, no threshold, as QF-059 was for DR-3/4/5):** at a covered-call question on a rebound after a selloff, the index-level cost of writing through a rebound (RW-2) and that the 30-delta index gave up roughly half as much as ATM in those years (RW-4, coarse) — index history, never transferred to a single name as a number.
4. **Not covered by any source:** PMCC short calls, partial coverage, single large-cap tech at retail size.

**Provenance:** RW-1..RW-7 → no constant; RW-1 / RW-2 / RW-4 → one readout line (QF-066).

## 5. Provenance map — every constant → its research basis

Read with `UPDATING.md` §3 (same rows → code + test). A WEAKENED verdict means the
constant was *deliberately* moved toward the corrected value; the row records why.

### 5a. Strategy constants (research-backed)

| FRAMEWORK rule | Constant(s) | Basis | Verdict (votes) | Conf. |
|---|---|---|---|---|
| §1 own-business gate (CC hard-reject / CSP advisory) | `filter own_business_6_18mo` (CC-only reject; CSP → advisory note) | GATE-1 / CL-14 | HOLDS-WC (0/3) | low |
| §1 liquidity gate (principle) | `filter chain_liquid` | GATE-2 | HOLDS-WC (0/3) | high |
| §1 liquidity sell-zone band | `marketdata._SELL_ZONE_DELTA=(0.10,0.37)` | GATE-2 | HOLDS-WC (0/3) | high |
| §1 event window (~15d, expiry-spans-earnings) | `filter event_within_15d` | CL-3 | HOLDS-WC (2/3) | med |
| §1 decline-speed gate (regime-independent, structure-aware) | `filter` regime-independent speed check (`_CRASH_SPEED_20D=−0.10`, fires on any `price_regime` when `return_20d` is present) + `marketdata.return_20d`. The *action* is structure-aware (owner decision, no new constant): new-capital structures (CSP) and any unrecognised/missing `structure` hard-reject; a covered call on stock **already held** is routed to the existing defensive clamps `_DOWNTREND_PARTIAL_COVERAGE_MAX=0.4` / `_DOWNTREND_PARTIAL_DELTA_MAX=0.20` when VRP is positive, and rejects when it is not. The slow-decline partial-only allowance stays in the `filter` downtrend branch, which is unchanged. | CL-10 / G-010 | WEAKENED (1/3) | med |
| §1.4 IV regime low/normal/high | `filter` iv branches | CL-7 (its "low-IV → light/no-write survives" residue is SUPERSEDED for the low branch by §4p, v2.10: low = size-down, not no-write) | WEAKENED (1/3) | med |
| §1.4 high-IV → wider strike only (no partial clamp) | `filter` (removed `partial_only`/`size`) | CL-7 | WEAKENED (1/3) | med |
| §1.4 VRP-proxy ≥3 vol-pt floor | `marketdata._MIN_VRP_SPREAD` | CL-13 | WEAKENED (2/3) | high |
| §1.4 iv_regime RV basis = 12-month HV | `marketdata._RV_WINDOW_REGIME=252` (`build_market_context` → `realized_vol_12m`; 30-day `realized_vol` retained for CL-9 sizing / readout — the SCR-1 ranking moved onto this 12-month leg in v2.11, next §7 row) | §4p VRP-T1 (the window Goyal–Saretto used) | 3-0 on the WINDOW only | high that this is the literature's construction; **adopting it as the per-name regime basis is a §4p design inference** (rec. 2 candidate (a), chosen as the only bar-computable option with a validated construction behind it) — NOT a validated single-name timing edge; the `iv_history.jsonl` series (rec. 3) is the validation path — pinned by `test_marketdata.py` |
| §1.4 low-VRP = size-down, not no-write | `filter` low branch (`overwrite: "size_down"`) + `regime` low-IV note | §4p VRP-T2/T7 | 3-0 (ranking-only) / absence | high (that no timing rule is validated) — pinned by `test_filter.py` / `test_regime.py` |
| §1.4 IVP selectivity floors 50/66 | `filter._IVP_FLOOR_DEFAULT/_SEMIS` | G-011 Q2; §4r (2026-09-06): index-level in-sample DIRECTION corroborated (AQR/Bondarenko VIX sorts), still no out-of-sample threshold test and no single-name evidence | advisory (refuted 2/3 → advisory) | **LOW** |
| §1.4 IVP/IVR divergence alarm 30pt | `filter._IVP_IVR_DIVERGENCE` | G-011 Q1/Q4 | advisory | **LOW** |
| §2 DTE target 30 / range 21–45 | `regime._DTE_TARGET`, `_DTE` | CL-6 | WEAKENED (0/3) | high |
| §2 strong-uptrend δ 0.10–0.15 + no-write default | `regime`/`filter` strong band, `delta_max=0.15` | CL-1 | WEAKENED (0/3) | high |
| §2 healthy-uptrend δ 0.18–0.32 | `regime` healthy band | CL-2 | WEAKENED (0/3) | high |
| §2 sideways δ 0.22–0.37 | `regime` sideways band | CL-2 | WEAKENED (0/3) | high |
| §2 PMCC LEAP 0.80–0.85 / 365–450 DTE | FRAMEWORK §2 (doc; not yet a constant) | CL-12 | HOLDS-WC (2/3) | med |
| §3 per-name realized-vol sizing | `portfolio.check_vol_sizing` (HV30 > 1.5× portfolio-median, warn-only) | CL-9 / G-009 | WEAKENED (1/3) | med |
| §5 management 21–35 DTE, earnings-print override | FRAMEWORK §5 (doc; no §3 pin) | CL-8 | WEAKENED (0/3) | high |
| §6 reversal-exposure framing | FRAMEWORK §6 (doc) | CL-11 | HOLDS-WC (2/3) | med |
| §honesty: index→single-stock is a category error | FRAMEWORK §honesty | CL-5 | **REFUTED** (0/3) | high |
| §7 screener ranker = cross-sectional IV minus **12-month** RV spread, ordering-only (v2.11) | `screener.screen` sort key `vrp_spread_12m` (`atm_iv − realized_vol_12m`, desc; the 30-day `vrp_spread` carried as a recent-quiet readout; no 12-month figure → excluded with reason, never a 30-day fallback); order inherited by `csp_lens` / `overwrite_lens` | SCR-1/SCR-2 (magnitudes killed) + §4p VRP-T1/T2 (the twelve-month window IS the validated construction, and it is validated as a ranking device only) | HOLDS (3-0 method / 2-1 transfer); window 3-0 | med (ordering) / **LOW** (within-universe discrimination in a ~25-name (research figure; the live universe runs ~46) set) — pinned by `test_screener.py` |
| §7 liquidity hard screen before ranking | `screener.screen` (`chain_liquid` required) | SCR-3 + GATE-2 | HOLDS-WC (2-1) | med |
| §7 directional richness = red flag, never attractiveness | FRAMEWORK §7 (doc; veto thresholds unresolved — §6 debt) | SCR-6/7/8 | HOLDS (mixed 2-1/3-0) | med |
| §7 never rank on IV level / premium yield / IVOL alone | FRAMEWORK §7 (doc + absent from `screener` sort key) | SCR-1 (no evidence) / SCR-5 / SCR-9 | HOLDS | high |
| §1.2 event gate reframed as risk control (forgoes +EV) | FRAMEWORK §1.2 rationale (doc; no constant change) | SCR-9 | HOLDS (3-0) | high |
| §7 spread lens short strike **0.20Δ** (FW-7.16, v2.12) | `screener._CNDR_SHORT_DELTA=0.20` (picked once by nearest \|delta\|, actual delta reported; no widen/shift search) | §4s ST-1 (Cboe CNDR methodology) | HOLDS (3-0) | high — **index-level, gross of costs (ST-3)**; single-name use is extrapolation (§4s caveats) — pinned by `test_spread_lens.py` |
| §7 spread lens protective wing **0.05Δ** (FW-7.16, v2.12) | `screener._CNDR_WING_DELTA=0.05` (same picker; a wing not beyond the short reads unavailable, never shifted) | §4s ST-1 (Cboe CNDR methodology) | HOLDS (3-0) | high — index-level, gross of costs; costs erode far-OTM wings most (ST-4) — pinned by `test_spread_lens.py` |
| §7 spread lens expiry closest to **30 DTE**, hold to expiration (FW-7.16, v2.12) | `screener._CNDR_DTE_TARGET=30` (`condor_structure` picks the listed expiry by \|DTE − 30\|, ties → nearer — a deterministic engineering tie-break, not evidence; `marketdata.spread_chain` receives it from the caller); management `backed` = hold-to-expiry, the 50–60%-of-credit exit is a labelled house convention (ST-10) | §4s ST-1 (Cboe CNDR methodology) | HOLDS (3-0) | high — index-level, gross of costs; the per-trade cap is HER `max_loss_usd` parameter (RISK-LEVELS L3), not a research constant — pinned by `test_spread_lens.py` |

### 5b. Conflicts to surface — resolution status

Every WEAKENED/REFUTED verdict that an in-schema constant could encode has now been
propagated (RED-test-first). The only items still open are **blocked on a data feed
we don't have** or are **doc-only** (no constant to pin). Status as of v2.3 (2026-06-24):

| Claim | Verdict | Status | Where propagated |
|---|---|---|---|
| CL-1 | WEAKENED | ✅ resolved (v2) | `regime` strong band (0.10,0.15); `filter delta_max=0.15` |
| CL-2 | WEAKENED | ✅ resolved (v2) | `regime._BASE` widened; overlap removed by keying `recommend` on regime |
| CL-6 | WEAKENED | ✅ resolved (v2) | `regime._DTE_TARGET=30`, `_DTE=(21,45)` |
| CL-7 | WEAKENED | ✅ resolved (v2) | `filter` high-IV → wider strike only (`partial_only`/`size` removed) |
| CL-13 | WEAKENED | ✅ resolved (v2) | `marketdata._MIN_VRP_SPREAD=0.03` (ratio **and** ≥3vp) |
| CL-9 | WEAKENED | ✅ resolved (v2.3) | `portfolio.check_vol_sizing` (HV30 > 1.5× median) |
| CL-10 | WEAKENED | ✅ resolved (v2.3) | `filter` decline-speed gate + `marketdata.return_20d` |
| CL-14 | (GATE-1 CSP) | ✅ resolved (v2.3) | `filter` own-business CC-only reject / CSP advisory |
| CL-5 | REFUTED | ◻️ doc-only (systemic warrant; no constant) | FRAMEWORK §honesty + §3 here |
| CL-8 | WEAKENED | ◻️ doc-only, untested (§5 mgmt, no §3 pin) | FRAMEWORK §5 |
| CL-12 | HOLDS-WC | ◻️ latent (PMCC not yet a constant) | when promoted, LEAP floor enters at 0.80 |
| **CL-4** | WEAKENED | ⛔ **blocked** — needs a hard IV-rank ≥35/45 gate, but there is **no historical-IV series** on the Polygon plan. The G-011 IVP scrape (advisory) is the implementable proxy; a hard gate stays deferred until a true IV-history feed exists. | G-011 (advisory only) |

CL-13 spike-suppression (IV>1.5× trailing-60d → fall back to IVP) is likewise blocked on
a trailing-IV series (BACKLOG G-011b). These two are the only verdicts not fully encoded,
and both are data-feed-blocked, not design-open.

### 5c. Operational / data-quality constants (engineering defaults — *not* strategy claims)

These keep the pipeline running on the available feed; they make **no** strategy claim and
are deliberately not dressed up as research-backed.

| Constant | Where | Justification |
|---|---|---|
| 50/200-day SMA + 1.05 strong-uptrend multiplier | `marketdata.classify_price_regime` | standard trend-following convention; a regime *proxy*, tunable |
| OI ≥100 / vol ≥10 | `marketdata` liquidity | data-quality proxy — no bid/ask quotes on this plan (GATE-2; `MARKETDATA.md`); non-binding for mega-cap semis |
| IV/RV ratio buckets 1.0 / 1.3 | `marketdata._IV_LOW/HIGH_RATIO` | VRP-proxy bucketing (CL-13 context); tunable, paired with the ≥3vp floor |
| `DEFAULT_MAX_SINGLE_NAME_PCT = 0.05` | `portfolio` | explicit **placeholder** — research leaves single-name sizing personal; `memory/` overrides |
| scan staleness `_STALE_AFTER_DAYS = 1` (calendar days) | `screener.scan_is_stale` | freshness nudge only (results are point-in-time; feed unreliable right after earnings — usage 2026-06-25); no strategy claim; memory-tunable via the override arg |
| scan enrichment shortlist "top 3–5" | SKILL.md Workflow 6 / SCREENER.md (procedure, not code) | forced by the no-bulk-scrape rule (one IVP ticker at a time), not a strategy number |
| §4 scorecard metrics (EV, capture, drag, Sharpe, Sortino) | `scorecard.py` | standard finance (definitional); not an edge claim, no adversarial verdict needed |
| `_MOMENTUM_SMA_WINDOW = 20` | `marketdata.held_long_momentum` | **house heuristic** (§4h HLD-1: no calibrated backing exists); warn-only conversation trigger, labeled in code and output |
| `_DISTRIBUTION_VOL_MULT = 1.5` | `marketdata.held_long_momentum` | **house heuristic** (§4h HLD-3: O'Neil's 2.5× was upside-calibrated; down-day transfer unproven); severity weight, never a gate |
| ATM-IV sampling: `_ATM_IV_TARGET_DAYS = 30`, `_ATM_IV_WINDOW_DAYS = (14, 50)` | `marketdata.sample_atm_iv` / `_atm_iv_chain` | sampling plumbing (2026-11-24): which listed expiry the scan's one ATM IV is read off. 50 is the pre-existing upper bound; 14 = 50 minus the 36-day widest gap between standard monthlies, so the date window always contains one. No threshold, but it selects the contracts `atm_iv` and `chain_liquid` read |
| `_STALE_PRINT_DAYS = 60` | `screener.attach_event_windows` | **owner decision** (phase-1 fix plan): a confirmed print older than this no longer clears FW-1.2; not research-derived |
| `_MAX_SPOT_LAG_TRADING_DAYS = 5` | `portfolio.held_to_expiry_counterfactual` | readout bound from the owner-approved phase-1 plan: an older stand-in spot is not scored as the expiry close; feeds no gate, size, or rank |
| dated-plans sweep `upcoming_days = 3` (calendar days) | `screener.dated_plan_sweep` | look-ahead window for the plan-reminder readout only (2026-08-11 build); reporting machinery — feeds no gate, size, or rank; a call parameter, overridable |

---

### §4u. SHARE-LOT ORDERING KEY — no evidence-backed ranking for staged single-stock entries among fundamentals-passed names; the share path stays a gate-only checklist (lite run, 2026-10-22)

**Decision served:** whether the Share-Path Checklist (RISK-LEVELS, QF-050; G-045 / G-048) may carry an ORDERING key across the 3–6 fundamentals-passed campaign names, or must stay gate-only. **Run:** `wf_a7c8b8de-b53`, lite tier, 53 agents / 0 errors, 10 sources fetched, 46 claims extracted, 12 verified (3-vote, 2-to-refute): 8 confirmed, 4 killed, 0 unadjudicated. **Verdict: NO ordering key survives.** Every surviving positive result is a large-universe long-short spread or a diversified-index DCA comparison; nothing tests ordering among a handful of names or single-name tranche timing.

**Refresh-by: 2027-04-20** (+180d; or earlier on a US post-2010 single-name 52-week-high replication, §6).

| # | Claim (as verified) | Vote | Source |
|---|---|---|---|
| SO-1 | 52-week-high effect is real cross-sectionally on all CRSP stocks 1963–2001: top-30%-minus-bottom-30% ≈ 0.65%/mo raw (1.06% ex-January) vs 0.38% Jegadeesh–Titman and 0.25% Moskowitz–Grinblatt (Fama–MacBeth regression-implied, all three entered jointly); no long-run reversal. Silent on post-2010 and on small universes. | 3-0 | George & Hwang, J. Finance 59(5) 2004 — https://www.bauer.uh.edu/tgeorge/papers/gh4-paper.pdf |
| SO-2 | Firm-level durability is weak: CRSP 1963–2009 individual strategy 0.43%/mo (t=1.74), industry version 0.46% (t=3.67), industry-neutral idiosyncratic 0.32% (t=1.60, n.s.); DGTW-adjusted industry 0.31% (t=3.74) vs idiosyncratic 0.04% (t=0.67). In 1995–2009 the individual and idiosyncratic strategies earn NO significant profit on raw or DGTW returns. The effect is mostly industry-level underreaction — the within-industry firm ranking the advisor would need is the weakest form. | 3-0 | Hong, Jordan & Liu, Pacific-Basin Finance J. 32 (2015) — https://gattonweb.uky.edu/faculty/lium/52weekhigh.pdf |
| SO-3 | Distance below the high matters for TAIL RISK of cross-sectional momentum portfolios: a 52-week-high-neutral momentum strategy has attenuated crashes and a higher Sharpe (US 1926–2015, international). Hedging evidence for a long-short book — NOT a single-name buy signal. (Abstract-level verification only; no effect sizes checked.) | 3-0, medium | Jeon & Byun, Financial Analysts J. 2023 — https://epublications.marquette.edu/fin_fac/164 |
| SO-4 | At country-index level momentum and long-horizon reversal coexist, leaving George & Hwang's "separates momentum from reversal" claim "open to question"; index-level 52-week-high strategies underperform plain momentum (Malin & Bornholt 2009; Bornholt & Malin 2011). Indirect, paywalled abstract. | 2-1, low | Du, Q. Rev. Econ. & Finance 48(1) 2008 — https://experts.nau.edu/en/publications/the-52-week-high-and-momentum-investing-in-international-stock-in/ |
| SO-5 | Tranche cadence: the only rigorous evidence is equal-increment DCA vs lump-sum on diversified index portfolios (US 1926–2011, UK 1976–2011, AU 1984–2011, rolling 10-yr windows): lump-sum wins ~2/3 of windows (60/40: 67/67/66%; 100% equity: 66/68/62%), average edge modest (+2.3% / +2.2% / +1.3% ending value), dispersion wide (in the US 5th-percentile window DCA finished ahead by roughly a fifth of the invested amount); 36-month DCA loses ~90% of US windows. Equal monthly increments only — nothing on price-conditional or pullback-triggered tranches. Confirms §4j LEAP-6. | 3-0 | Vanguard (Shtekhman, Tasopoulos & Wimmer, 2012; third-party mirror, text matched) — https://militarymoneymanual.com/wp-content/uploads/2021/08/Dollar-Cost-Averaging-Just-Means-Taking-Risk-Later-Vanguard.pdf |
| SO-6 | **NO-EVIDENCE:** distance-below-high / pullback depth as a BUY signal for a single fundamentals-passed name — no supporting source survived; the two claims that tried to characterize it (anchoring reading 1-2; pullback-as-crash-signal 0-3) were both refuted. | absence, high | — |
| SO-7 | **NO-EVIDENCE:** momentum, short-term reversal, idiosyncratic volatility, analyst-revision breadth as a within-portfolio ranking key for 3–6 names; no study tests any key at that universe size or at single-name tranche horizon. The McLean–Pontiff decay figures (−26% post-sample / −58% post-publication) were REFUTED 1-2 on sourcing (mirror) and are not relied on. | absence, high | — |

**Killed at verification (not evidence):** the "anchoring implies buy-near-the-high" reading (1-2); "pullback depth is a crash/speculation signal" (0-3); "the effect concentrates in small / young / low-coverage firms and the 52-week-low signal is unprofitable" (0-3 — plausible, unsourced here); the McLean–Pontiff decay quantities (1-2).

**Constant → evidence:** NONE introduced. Provenance row: *share-path ordering key → no constant (gate-only checklist stands; G-045 verdict reaffirmed, G-048 PARKED with evidence against)*. Readout-only use permitted: the SO-2 industry-vs-firm split is a caution against ranking names within one cluster (ai-semis campaigns) by proximity to the high.

**Caveats (verbatim from the run):** every surviving result is a large-universe or index result, applicability is by analogy only; data end 2001 / 2009 / 2011 / 2015 with no US post-2010 single-name replication found; SO-3 abstract-only; SO-4 split vote on a paywalled abstract; Vanguard tests only equal-increment schedules. NO-EVIDENCE means the sources reached were silent, not that the literature is exhausted.

## 6. Open research debt (NOT live evidence — needs rework + re-verification before building)

**Re-write-after-selloff debt (2026-11-23, §4v):** (Q1) does the SINGLE-STOCK volatility premium (implied minus subsequently realized) turn negative during and just after a sharp stock-specific decline, and over what horizon does it normalise — the index-level 2–3 month result (DR-4) has no single-stock counterpart; (Q2) is call premium sold on or just after a 10–30% news-driven rebound day rich or poor against subsequently realized volatility, and how fast does implied volatility fall afterward; (Q3) any test of CONDITIONAL overwriting (suspend after a selloff; write only when a trend / momentum / implied-vs-realized signal is on) against always-on writing, net of costs, single stocks or indexes; (Q4) does partial coverage or farther-OTM writing preserve materially more of a post-crash rebound per unit of income given up — only the always-on BXM-vs-BXMD calendar-year comparison exists. Until one closes, BACKLOG G-052 (a re-write rule) cannot clear the bloat gate.

**LEAP entry-timing / exit debt (2026-10-05, §4t):** (Q1) option-LEVEL test of deep-ITM (0.75–0.90Δ, 18–36mo) long-call entries by distance below the trailing high vs at the high — forward option return and max drawdown; (Q2) does a close-based support-break exit on a held deep-ITM LEAP beat hold-to-thesis-change net of whipsaw re-entry (§4h's 0-3 equity stop-loss kill is the only prior); (Q3) the motivating entry sample is a handful — a house empirical test on `store/` entries needs ≥ 20 closed LEAP cycles before it means anything. Until answered: no numeric pullback leg (G-043 PARKED with evidence against), no hard exit (REJECT).

**Share-lot ordering debt (2026-10-22, §4u):** (Q1) a US post-2010 (2010–2025) out-of-sample test of the stock-level 52-week-high signal in the large-cap / high-coverage / high-institutional segment; (Q2) any study of price-conditional or drawdown-triggered single-stock tranche rules vs equal-increment DCA / lump-sum on a risk-adjusted or drawdown basis; (Q3) whether the INDUSTRY-level 52-week-high effect (Hong–Jordan–Liu) says anything when all candidates share one sector, or collapses to the insignificant idiosyncratic component; (Q4) the correct post-publication shrinkage for 52-week-high / momentum from the published McLean–Pontiff (J. Finance 2016), not a mirror. Until answered: no ordering key (G-048 PARKED with evidence against; the share_path block is a readout, never a rank).

**LEAP-lens debt (2026-07-06, §4j):** (Q1) a LEAP-tenor cheapness measure better than
30-day IVP (IV rank on 12–24mo constant-maturity IV; LEAP extrinsic as % of spot) —
computable from the existing feed? *(Q1 operational half CLOSED as an
OWNER PARAMETER, not evidence: deep-ITM LEAP entries (0.75+Δ, 18–36mo) gate on the
target contract — originally raw extrinsic ≤15% of premium; re-based
(B-007) to VOL-ONLY extrinsic ≤12%, the rate carry K(1−e^(−rT)) decomposed out —
The user's recorded risk choices after deliberation BUILDs, stated at every entry;
RISK-LEVELS.md market-condition table + core-LEAP checklist, UPDATING.md B-007
changelog. The research questions — constant-maturity IV rank, tenor
backtests — remain open.)*; (Q2) does "cheap vol + cheap valuation" have joint
support under other names (low-vol/value interaction), or do the filters select the same
names; (Q3) in-house backtest of 0.75–0.85Δ vs ATM 18–36mo single-stock calls
(total-return efficiency, path risk) — nothing exists; (Q4) does staging in halves ever
beat lump entry for long options once the delayed tranche's theta is priced, and in
which IV/path regimes.

**Asia-flag debt (2026-07-06, §4i):** (Q1) direct empirical test of KRX 000660/005930
overnight returns → US-semis open-to-close, controlling for NQ futures — a cheap in-house
backtest would settle exploitability definitively; (Q2) how much of a big Hynix/Samsung
move is already in US-semis premarket + NQ futures by ~9:00 ET (measurable; the crux of
context-vs-edge); (Q3) do oligopoly earnings/guidance moves transmit differently than
KOSPI-wide macro moves (unanswered — nothing survived); (Q4) robust sigma lookback/
multiplier given the 2026 regime shift (daily sigma expanded severalfold in months).

**Held-longs trigger debt (2026-07-06, §4h):** (Q1) do downside distribution-day/breakdown
hit rates exceed the ~57% upside base rate — does flat-hit-rate/rising-magnitude hold in
the down direction; (Q2) does CC-over-PP ordering survive conditioning on the actual event
(single-stock momentum break with IVR>50) vs unconditional index samples; (Q3) realized
whipsaw cost of a defensive overwrite (how often is the post-break short call run over by a
V-bounce; does strike-above-swing-high beat delta-targeted strikes); (Q4) does 2-of-3
signal stacking (SMA break / distribution volume / failed retest) improve single-stock
precision over any single signal — untested anywhere.

These returned **NEEDS-REWORK 3/3** ("not safe to build from") in the research-agenda pass.
Unlike §4d's salvageable pair, they failed at the formula level and need rework *before* a
re-verification pass — they are not eligible to fold into §4 as live claims. Tracked here +
in `BACKLOG.md` Parked. Each line records the failing lenses and what must change first.

- **Topic 2 — Vol/IV-regime classifier (`regime.py`), P0.** 3/3. Yang-Zhang `k` claim false
  (`k=0.34/(1.34+(N+1)/(N−1))→0.145`, not 0.34); standardize IVP to `/252`; reconcile the
  halfsize NVRP band (1.0,1.30) vs coded (1.0,1.15); re-source every threshold (30/50/80 buckets,
  25-pt divergence, NVRP 1.15, 5pp backwardation are unsourced); add American-exercise/dividend
  guard; disclose the ORATS no-semis gap. **HARD STOP** until re-verified.
- **Topic 3 — Earnings / event-risk, P1.** 3/3. IV-from-straddle dropped the ×1.25
  Brenner-Subrahmanyam factor (understates IV ~20%) + a 10× decimal error; re-attribute H/I
  thresholds (iPresage vs Milian vs author-synthesis); add the dividend early-assignment rule.
- **Topic 4 — CSP gate & scorecard, P1.** ✅ **REWORKED 2026-07-03 → §4e** (deep-research
  fan-out, 23/25 claims confirmed). EV pinned to `EV_PV = prem_net − P_BSM` with N(−d2)
  assignment probability + 3 test vectors; American/dividend-aware richness band; all numeric
  thresholds and the CSP/CC/LEAP rule ship AUTHOR-SYNTHESIZED (no source survived). The
  original Topic-4 findings stay dead — cite §4e only. CSP gate spec now eligible for
  deliberation → BUILD (E-005); ties to GATE-1's CSP scope (CL-14).
- **Topic 5 — Existing-LEAP & PMCC management, P1.** ✅ **REWORKED 2026-07-03 → §4f**
  (deep-research fan-out, 20/25 claims confirmed, vectors maintainer-reproduced). Dividend
  early-assignment rule lands exchange-sourced (the corpus's best-sourced item); all three
  test vectors recomputed BSM-consistent; PMCC vs standalone loss-stops separated;
  short-call delta re-attributed (TradingBlock only); "rolling resets the LTCG clock"
  REFUTED 0-3 → advisory flag only. Originals stay dead — cite §4f only. Manage-position
  gate spec now eligible for deliberation → BUILD (E-005).
- **Topic 7 — Forward estimates / semis KPIs (`marketdata.py` guard), P2.** 3/3. Resolve the
  staleness-vs-reliability contradiction (hard auto-discard >90d before the weighted score);
  `basis_gap_pct` must use `abs()`; backlog labels must match the threshold table; stamp every
  test vector with fiscal-year + as-of date.
- **Screener open questions (§4g pass, 2026-07-06 — advisory ranker ships anyway; these
  bound its confidence).** (1) Does cross-sectional IV−RV retain net-of-cost *ordering*
  power post-2016, specifically within a small (~25-name) uniformly-liquid mega-cap universe
  where dispersion is compressed? (2) Any direct evidence for the two untested rankers (BSM
  EV net of costs; premium-yield-per-assignment-risk) or for realized-vol-stability windows
  as a filter? — none surfaced. (3) **Operational veto thresholds for directional-richness
  red flags** (smirk-steepness percentile, call−put IV spread, prior-month put-IV innovation)
  — published effects are decile/quintile sorts over thousands of names; converting them to
  a 25-name veto needs its own pass **plus a data source** (Polygon chain snapshot has
  per-contract IV — a skew proxy is computable — but no IV history for run-ups). (4) How much
  of the liquid-tercile edge survives the IPCA risk-adjustment critique + two decades of
  anomaly decay?

**Resolved audit items:**
- **CL-14 — scope-split GATE-1 (own-the-business) to covered-calls-only** ✅ done (v2.3):
  `filter` now hard-rejects on own-business for covered calls only; for CSPs it is advisory
  (the operative test is `assignment_acceptable`). Raised by the GATE-1 boundary + magnitude
  verifiers (2026-06-24). Still open as a *recalibration*: the 6–18mo horizon is uncalibrated
  (semis cyclical recovery argues 18–36mo) — left as a soft default, not re-verified.

---

## 7. Background — the v1 synthesis (distilled; full prose in git history)

The original `deep-research-report.md` was a broad synthesis ("Building a Repeatable Edge in
Tech Options"). It was **not** itself 3-vote verified; its load-bearing claims were
retro-audited as CL-1..CL-13 (§4b). Its durable conclusions, kept here for context:

- **Edge comes from process, not premium maximization.** A repeatable edge in covered calls /
  LEAP structures comes from process quality, strike discipline, regime adaptation, and risk
  control — not from maximizing monthly "income." Premium yield ≠ edge.
- **OTM / ~30-delta over ATM (index evidence).** As of Mar-2026 Cboe factsheets: S&P 500 TR
  ~10.9–11.1% / vol ~15% / Sharpe 0.54; BXM (ATM) 8.4% / 10.7% / 0.53 (too much upside given up);
  BXY (2% OTM) 10.1% / 12.0% / 0.57; **BXMD (30Δ) 10.4% / 12.9% / 0.59** — the best "default"
  overwrite evidence. These are theoretical pre-tax *index* stats — design evidence, not a
  single-stock promise (the §3 caveat, hardened by CL-5).
- **Default mechanics:** 30–45 DTE, 0.20–0.30Δ core; 0.10–0.20Δ partial in strong uptrends;
  0.25–0.35Δ sideways/high-IV; deep-ITM LEAP (0.70–0.85Δ, later raised to 0.80–0.85 by CL-12) +
  short 30–45 DTE OTM call for PMCC. Quarterly/monthly beats weeklies (gamma + slippage + commission).
- **Underlier selection:** start with the business — recurring revenue, real FCF, net cash,
  liquid chains across 30–90 DTE + LEAP maturities, sane valuation vs own history. Keep a sector
  event calendar (peer earnings reprice your IV).
- **Risk management:** manage the Greek package, not a premium stream; small single-name sizing;
  portfolio exposure limits (short-call notional, one-subindustry, count of earnings-in-a-month,
  net long LEAP vega); the metric that matters is the realized IV−RV spread *after costs and taxes*.
- **Counterarguments taken seriously:** AQR — a covered call bundles short-vol with an
  *uncompensated reversal* exposure (CL-11); Chicago Fed 2025 — the VRP edge is weaker in recent
  decades (CL-4). Option selling is not a free lunch, and the lunch is less free than it used to be.
- **Limitation:** the most rigorous evidence is on diversified index strategies; the single-stock
  tech framework is evidence-based synthesis, not a fresh live backtest.

---

## 8. Sources (consolidated evidence base)

Deduped across the v1 synthesis, the claims audit, the research-agenda findings, and the G-011
gate-metric pass. The anchor sources for the live-claim posture are Carr & Wu (2009),
Dew-Becker & Giglio / Chicago Fed (2025), the Cboe benchmark factsheets, S&P DJI SPXCC, AQR
covered-call papers, and the ORATS covered-call backtest.

- Dew-Becker & Giglio (2025), "The Decline of the Variance Risk Premium: Evidence from Traded and Synthetic Options," Chicago Fed WP 2025-17 — https://www.chicagofed.org/publications/working-papers/2025/2025-17 (and SSRN 5525882)
- Carr & Wu (2009), "Variance Risk Premia," Review of Financial Studies 22(3):1311–1341 — https://engineering.nyu.edu/sites/default/files/2019-01/CarrReviewofFinStudiesMarch2009-a.pdf
- Driessen, Maenhout & Vilkov (2009), "The Price of Correlation Risk," Journal of Finance — https://onlinelibrary.wiley.com/doi/abs/10.1111/j.1540-6261.2009.01467.x
- Israelov & Nielsen (2015), "Covered Calls Uncovered," Financial Analysts Journal 71(6) — https://www.aqr.com/Insights/Research/Journal-Article/Covered-Calls-Uncovered
- AQR, "Covering the World: Global Evidence on Covered Calls" (2017) — https://www.aqr.com/Insights/Research/Working-Paper/Covering-the-World-Global-Evidence-on-Covered-Calls
- AQR, "Covered Calls and Their Unintended Reversal Bet" — https://www.aqr.com/Insights/Research/White-Papers/Covered-Calls-and-Their-Unintended-Reversal-Bet
- Da, Liu & Schaumburg (2014), "Decomposing Short-Term Return Reversal," NY Fed Staff Report 513 — https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr513.pdf
- Malkiel, Rinaudo & Saha (2018), "Option Writing: Using VIX to Improve Returns," Journal of Derivatives 26(2) — https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3228589
- Hill, Balasubramanian, Gregory & Tierens (2006), "Finding Alpha via Covered Index Writing," FAJ 62 — https://www.semanticscholar.org/paper/d98ea4c238382d33656196c1c12446f40d1352d9
- Andersen, Fusari & Todorov (2017), "Short-Term Market Risks Implied by Weekly Options," NBER WP 21491 / Journal of Finance 72 — https://www.nber.org/papers/w21491
- "Sizing the Risk: Kelly, VIX, and Hybrid Approaches in Put-Writing on Index Options," arXiv:2508.16598 — https://arxiv.org/html/2508.16598v1
- Cboe/Wilshire (2019), "Options-Based Benchmark Indexes: Performance, Risk and Return" — https://cdn.cboe.com/resources/spx/wilshire-options-based-benchmark-indexes-2019.pdf
- Cboe BuyWrite Indices Methodology / BXMD & BXM dashboards — https://www.cboe.com/us/indices/dashboard/bxmd/ ; https://www.cboe.com/us/indices/dashboard/bxm/

Topic-4 rework pass (2026-07-03, §4e — 20 fetched, all load-bearing figures verified against primaries):
- Ennis Knupp (2009), PUT index study 1986–2008 — https://cdn.cboe.com/resources/education/research_publications/PUTIndexEnnisKnupp.pdf
- Asset Consulting Group (2012), option-based benchmark indices — https://cdn.cboe.com/resources/indices/documents/pap-assetconsultinggroup-cboe-feb2012.pdf
- Hewitt EnnisKnupp (2012), BXM study — https://cdn.cboe.com/resources/education/research_publications/HewittEnnisKnupp-BXM-(2012).pdf
- Bondarenko (2019), PUT/WPUT 1986–2018 — https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3393940
- Bondarenko (2019), "Historical Performance of Put-Writing Strategies" (Cboe/UIC; Exhibit 31 VIX-quintile sort, §4r) — https://cdn.cboe.com/resources/education/research_publications/PutWriteCBOE19_v14_by_Prof_Oleg_Bondarenko_as_of_June_14.pdf
- Israelov & Nielsen / AQR (2015), "Still Not Cheap: Portfolio Protection in Calm Markets," JPM Summer 2015 (Exhibits 6 & 8 VIX-decile sorts, §4r) — https://www.aqr.com/-/media/AQR/Documents/Journal-Articles/JPM-Still-Not-Cheap.pdf
- Dew-Becker & Giglio, "The decline of the S&P 500 variance risk premium" (draft 2026-06-02, §4r primary) — https://www.dew-becker.org/documents/option_decline.pdf
- Cboe BXM factsheet (as of 2026-05-29; BXM below S&P 500 TR on Sharpe/Sortino, full history) — https://cdn.cboe.com/resources/indices/factsheet/CboeGlobalIndices_BXM-Index.pdf
- Kapadia & Zekhnini (2019), "Do idiosyncratic jumps matter?", JFE 131(3) — https://www.sciencedirect.com/science/article/abs/pii/S0304405X18302393
- NYU Derivatives lecture 8 (American parity bounds + dividend adjustment, primary for CSP-2/3) — https://math.nyu.edu/~cai/Courses/Derivatives/lecture8.pdf
- Case Western ch.6 option-price properties — https://faculty.weatherhead.case.edu/phr/textbook/Chapter6ps.pdf
- IRS Publication 550 (short-option premium = STCG) — https://www.irs.gov/publications/p550
- Wikipedia, Black–Scholes model (N(d₋) = P(ITM) under Q) — https://en.wikipedia.org/wiki/Black%E2%80%93Scholes_model
- GlobalCapital, "Option delta versus probability to exercise" — https://www.globalcapital.com/article/28mwtvkodfvd0968sq6m8/derivatives/option-delta-versus-probability-to-exercise

Topic-5 rework pass (2026-07-03, §4f — 21 fetched; dividend rule is the only exchange-tier item):
- OIC / CBOE dividend early-assignment education (primary for LEAP-1; CBOE ×2, Fidelity, Options Playbook, TradeStation corroborate)
- 26 U.S.C. §1234(b) via Cornell LII (STCG on short-option premium, statute-verified) — https://www.law.cornell.edu/uscode/text/26/1234
- tastytrade, "Long Call Diagonal Spread" (PMCC max loss = net debit) — https://tastytrade.com/learn/trading-products/options/long-call-diagonal-spread/
- TradingBlock PMCC guide (only verified numeric short-delta source: <0.30, 0.15 floor, >0.35 danger)

Screener pass (2026-07-06, §4g — 21 fetched; all load-bearing quotes verified against primary full texts):
- Goyal & Saretto (2009), "Cross-Section of Option Returns and Volatility," JFE 94(2) — https://papers.ssrn.com/sol3/papers.cfm?abstract_id=889947 (full text via Purdue CIBER WP: https://docs.lib.purdue.edu/ciberwp/55/)
- Cao & Han (2013), "Cross section of option returns and idiosyncratic stock volatility," JFE 108(1) — https://www-2.rotman.utoronto.ca/facbios/file/Han_JFE_published.pdf
- Xing, Zhang & Zhao (2010), "What Does the Individual Option Volatility Smirk Tell Us About Future Equity Returns?", JFQA 45(3) — https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1107464
- Cremers & Weinbaum (2010), "Deviations from Put-Call Parity and Stock Return Predictability," JFQA 45(2) — https://papers.ssrn.com/sol3/papers.cfm?abstract_id=968237
- An, Ang, Bali & Cakici (2014), "The Joint Cross Section of Stocks and Options," Journal of Finance 69(5) — https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1533089
- Muravyev & Pearson (2020), "Options Trading Costs Are Lower than You Think," RFS 33(11) — https://academic.oup.com/rfs/article-abstract/33/11/4973/5732665
- Dubinsky, Johannes, Kaeck & Seeger (2019), "Option Pricing of Earnings Announcement Risks," RFS 32(2) — slides: https://www.stern.nyu.edu/sites/default/files/assets/documents/NYU%20conference%20Johannes%20final.pdf
- Ruan (2019), "Cross Section of Option Returns and Volatility-of-Volatility," J. Financial Markets — https://www.sciencedirect.com/science/article/abs/pii/S1386418118300818
- daystoexpiry PMCC guide (15-20% stock-decline stop; NO LEAP-percentage trigger — verified negative) — https://www.daystoexpiry.com/blog/poor-mans-covered-call
- Fidelity, tax implications of covered calls — https://www.fidelity.com/learning-center/investment-products/options/tax-implications-covered-calls
- Cboe Insights, "Cash-Secured Put Writing in a Low Equity Return Environment" — https://www.cboe.com/insights/posts/generating-income-and-managing-risk-cash-secured-put-writing-in-a-low-equity-return-environment/
- Cboe, "SPX 0-DTE Options Jump to Record 62% Share" — https://www.cboe.com/insights/posts/spx-0-dte-options-jump-to-record-62-share-in-august/
- Ibbotson Associates (2004), Cboe BXM Case Study — https://cdn.cboe.com/resources/education/research_publications/IbbotsonAug30final.pdf
- Callan Associates (2006) BXM Evaluation (via Born to Sell) — https://www.borntosell.com/covered-call-blog/evaluation-of-buy-write-strategy
- S&P DJI, "The S&P 500 Stock Covered Call Index (SPXCC): Why, When and How It Works" — https://www.spice-indices.com/idpfiles/spice-assets/resources/public/documents/research-sp-500-stock-covered-call-index-why-when-and-how-it-works.pdf
- S&P Technology Select Sector 30% Delta Covered Call Index — https://www.spglobal.com/spdji/en/indices/multi-asset/sp-technology-select-sector-30-delta-covered-call-index/
- ProShares, "Covered Call ETFs: The Myth of Downside Protection" — https://www.proshares.com/browse-all-insights/insights/covered-call-etfs-the-myth-of-downside-protection
- ProShares, "Covered Call Strategies: Balancing Yield and Total Return" — https://www.proshares.com/browse-all-insights/insights/covered-call-strategies-balancing-yield-and-total-return
- OptionMetrics, "Dynamic Covered Calls on Magnificent 7 Stocks" (2024) — https://optionmetrics.com/blog/dynamic-covered-calls-on-magnificent-7-stocks/
- OptionMetrics, "Selling Saturdays: Weekend Risk Premia in 1DTE Put-Write Strategies" — https://optionmetrics.com/blog/selling-saturdays-weekend-risk-premia-in-1dte-put-write-strategies/
- ORATS / ORTS, "Covered Call Backtest: Finding the Best Maturity, Strike, IV, and Earnings Methods" — https://orats.com/blog/covered-call-backtest-finding-the-best-maturity-strike-iv-and-earnings-methods (Medium mirror: https://medium.com/option-research-technology-services/...b0a2ac609267)
- ORATS, "Which Diagonal Put Spread Strategy Is Right For You?" — https://orats.com/blog/which-diagonal-put-spread-strategy-is-right-for-you
- ORATS, "Earnings Straddles: Strong Season 2026" — https://orats.com/blog/earnings-straddles-strong-season-2026
- SpinTwig efficiency backtests (via 7 Circles) — https://the7circles.uk/options-11-spintwig-efficiency/
- datadrivenoptions.com diagonal backtest — https://datadrivenoptions.com/backtest-diag/ ; PMCC guide — https://datadrivenoptions.com/poor-mans-covered-call/
- Aptus Capital, "Options Case Study: Benefits of Actively Managed Shorter-Term Covered Calls" — https://aptuscapitaladvisors.com/options-case-study-benefits-of-actively-managed-shorter-term-covered-calls/
- Nasdaq Dorsey Wright, "Optimizing a Covered Call Strategy" (2025) — https://dorseywright.nasdaq.com/research/bigwire/2025/05/27/05-27-2025/optimizing-a-covered-call-strategy
- Atlas Capital, "Covered Calls: A Good Year for a Bad Idea" — https://atlasca.com/covered-calls-a-good-year-for-a-bad-idea/
- Robert Huebscher, "Covered Call ETFs Are Weapons of…" — https://roberthuebscher.substack.com/p/covered-call-etfs-are-weapons-of
- Roundhill, "XDTE: Not Your Average Covered Call Strategy" / "The Next Generation of Income" — https://blog.roundhillinvestments.com/xdte-not-your-average-covered-call-strategy
- Investing.com, "JEPQ Outperforms Nasdaq Decline" — https://www.investing.com/analysis/jepq-outperforms-nasdaq-decline-as-covered-call-strategy-gains-focus-200677972
- ETF Central, "Covered Call ETFs: How Did They Perform in the 2022 Bear Market?" — https://www.etfcentral.com/news/covered-call-etfs-how-did-they-perform-2022-bear-market
- OptimizedPortfolio, "QYLD" — https://www.optimizedportfolio.com/qyld/ ; PortfoliosLab QQQ/QYLD — https://portfolioslab.com/tools/stock-comparison/QQQ/QYLD
- Pricing event risk: concave implied volatility curves, Review of Finance (2025) — https://academic.oup.com/rof/article/29/4/963/8079062
- Barth & So (2014), "Non-Diversifiable Volatility Risk and Risk Premiums at Earnings Announcements," Accounting Review — https://www.gsb.stanford.edu/faculty-research/publications/non-diversifiable-volatility-risk-risk-premiums-earnings
- Dubinsky & Johannes, "Option Pricing of Earnings Announcement Risks" — https://research.vu.nl/en/publications/option-pricing-of-earnings-announcement-risks/
- de Silva et al., "Losing is Optional: Retail Option Trading and Expected Announcement Volatility" (MIT IDE / AEA 2025) — https://www.timdesilva.me/files/papers/losing_optional.pdf
- iPresage, "Earnings IV Crush Research" — https://www.ipresage.com/research/earnings-iv-crush
- TradingRiot, "Volatility Trading Around Earnings" — https://blog.tradingriot.com/p/volatility-trading-around-earnings
- EarningsWatcher (Medium), "How We're Framing NVDA Earnings: Long Vol Lottos vs Defined-Risk Short Vol" — https://medium.com/@EarningsWatcher/...b948394b0fea
- Saxo, "Micron defies the vol calm" / "MU Q3 earnings pricing" (2026) — https://www.home.saxo/content/articles/options/options-brief--micron-defies-the-vol-calm--22-june-2026-22062026
- Risk.net, "Earnings Moves and Pre-Earnings Implied Volatility" — https://www.risk.net/journal-of-risk/7960706/earnings-moves-and-pre-earnings-implied-volatility
- RobotWealth, "The Volatility Risk Premium in a Tumultuous Market" — https://robotwealth.com/the-volatility-risk-premium-in-a-tumultuous-market/
- SharpeTwo, "Variance Risk Premium: The Complete Guide" — https://sharpetwo.com/blog/variance-risk-premium/
- StrikeWatch, "Systematic Short-Vol Strategies: VRP Quant Framework" — https://www.strike-watch.com/lab/variance-risk-premium-systematic-trading-guide
- Options Analysis Suite, VRP / IV-vs-RV docs — https://www.optionsanalysissuite.com/documentation/variance-risk-premium
- FlashAlpha, "Complete Guide to Options Volatility" / "IV Rank vs IV Percentile" — https://flashalpha.com/articles/complete-guide-options-volatility
- Barchart, "IV Rank vs IV Percentile" — https://www.barchart.com/education/iv_rank_vs_iv_percentile
- Volatility Box, "Historical vs Implied Volatility" / "How to Use Volatility to Select Covered Call Strikes" — https://volatilitybox.com/research/historical-volatility-vs-implied-volatility/ ; https://volatilitybox.com/research/how-to-use-volatility-to-select-covered-call-strikes/
- Quantpedia, "Volatility Risk Premium Effect" / "Short-Term Reversal in Stocks" — https://quantpedia.com/strategies/volatility-risk-premium-effect ; https://quantpedia.com/strategies/short-term-reversal-in-stocks
- OnlyVIX, "Quick Note on CBOE Buy-Write Indexes" (2015) — http://onlyvix.blogspot.com/2015/08/quick-note-on-cboes-buy-write-indexes.html
- Resonanz Capital, "Dispersion Trading and the DSPX Index" — https://resonanzcapital.com/insights/dispersion-trading-and-the-dspx-index
- Mott Capital, "Volatility Dispersion Trade S&P 500" — https://mottcapitalmanagement.com/volatility-dispersion-trade-sp500/
- km3am, "Understanding Dispersion" — https://www.km3am.com/post/understanding-dispersion-a-simple-guide-to-profit-from-inefficiencies-in-volatility
- Fidelity, "Tax Implications of Covered Calls" — https://www.fidelity.com/learning-center/investment-products/options/tax-implications-covered-calls
- CashFlowMachine, "Covered Call Tax Treatment" / "Delta Selection Guide" — https://cashflowmachine.net/covered-call-tax-treatment/ ; https://cashflowmachine.net/covered-call-delta-selection-guide/
- Alvarez Quant Trading, "Inverse Volatility Position Sizing" — https://alvarezquanttrading.com/blog/inverse-volatility-position-sizing/
- BestETF, "IGV vs SOXX ETF Comparison" — https://www.bestetf.net/compare/IGV-vs-SOXX/
- AlphaQuery, NVDA/MSFT/AVGO/etc. Historical Volatility — https://www.alphaquery.com/stock/NVDA/volatility-option-statistics/30-day/historical-volatility
- Tickeron, "Software vs Semiconductors: Historic 2026 Gap" — https://tickeron.com/trading-investing-101/how-retail-traders-should-deal-with-the-softwaresemiconductor-gap-in-2026/
- Benzinga, "Semiconductor Stocks See Rare Surge as SOX Index Hits Dot-Com-Era Volatility" — https://www.benzinga.com/markets/market-summary/26/06/60034663/...
- StockCharts, "The Claude Crash: How AI Triggered a Historic Selloff in Software Stocks" — https://articles.stockcharts.com/article/the-claude-crash-how-ai-triggered-a-historic-selloff-in-software-stocks/
- SaaStr, "The SaaS Rout of 2026" — https://www.saastr.com/the-saas-rout-of-2026-is-even-worse-than-you-think...
- Blue Collar Investor: "Single Best Delta? None" / "Portfolio Overwriting NVDA Using IV" / "Selecting Best LEAPS Strike" / "Bid-Ask Spread" — https://www.thebluecollarinvestor.com/
- Option Alpha, "Poor Man's Covered Call" — https://optionalpha.com/learn/poor-mans-covered-call
- daystoexpiry.com, "PMCC Complete Guide" / "The 21 DTE Rule Explained" — https://www.daystoexpiry.com/blog/poor-mans-covered-call ; https://www.daystoexpiry.com/blog/the-21-dte-rule-explained-when-and-why-to-close-options-positions-early
- TradeStation, "Poor Man's Covered Call Strategy" (2026) — https://www.tradestation.com/insights/2026/04/07/poor-mans-covered-call-strategy/
- traderc.com, "21-DTE / 50% Profit Exit" — https://traderc.com/21-dte-50-percent-profit-exit-options/
- ApexVol, NVDA options profile / covered-call strategy pages — https://apexvol.com/options/nvda ; https://apexvol.com/strategies/covered-call
- ThetaEdge, "ITM vs OTM Strikes" / "High IV vs Low IV for Covered Calls" — https://thetaedge.ai/blog/high-iv-vs-low-iv-best-conditions-covered-calls
- Snider Advisors, "Trade Covered Calls Around Earnings" / "Weekly vs Monthly" — https://www.snideradvisors.com/blog/trade-covered-calls-around-earnings/
- Born to Sell, "Weekly vs Monthly" / "Earnings Season" — https://www.borntosell.com/covered-call-blog/weekly-vs-monthly
- Harbourfront, "Effectiveness of Covered Call Strategy in Developed and Emerging Markets" — https://blog.harbourfronts.com/2025/10/20/effectiveness-of-covered-call-strategy-in-developed-and-emerging-markets/
- RexShares, "Why Implied Volatility Matters for Your Options Income Strategy" / "Covered Call ETF Selection Guide" — https://www.rexshares.com/why-implied-volatility-matters-for-your-options-income-strategy/
- Rational Reminder, Episode 375 (single-stock covered-call fund data) — https://rationalreminder.ca/podcast/375
- DayTrading.com, "Covered Calls Sharpe Ratios" (Ježo 2023 summary) — https://www.daytrading.com/covered-calls-sharpe-ratios
- FernUni Hagen, "How to Harvest Variance Risk Premiums for the Long-Term Investor" — https://www.fernuni-hagen.de/bwlbuf/docs/how_to_harvest_variance_risk_premiums_for_the_long-term_investor_.pdf
- VinegarHill FinanceLabs — Black-Scholes-Merton Greeks: https://sites.google.com/view/vinegarhill-financelabs/black-scholes-merton/black-scholes-greeks
- QuantStart — Implied Volatility via Newton-Raphson: https://www.quantstart.com/articles/Implied-Volatility-in-C-using-Template-Functions-and-Newton-Raphson/
- arXiv 2207.09033 — NR + Automatic Differentiation for IV (binomial model): https://arxiv.org/html/2207.09033v3
- Derivatives Academy — Bjerksund & Stensland 2002: https://derivativesacademy.com/storage/uploads/files/modules/resources/1703192811_bjerksund_stensland_2002_closed_form_valuation_of_american_options.pdf
- Academia.edu — Binomial/trinomial trees vs Bjerksund-Stensland: https://www.academia.edu/71234281/
- Fidelity — Dividends and Options Assignment Risk: https://www.fidelity.com/learning-center/investment-products/options/dividends-options-assignment-risk
- IBKR Quant — Implied Volatility: Formulation, Computation, Robust Numerical Methods: https://www.interactivebrokers.com/campus/ibkr-quant-news/implied-volatility-formulation-computation-and-robust-numerical-methods/
- QuantiPy — IV via Newton-Raphson in Python: https://quantipy.wordpress.com/2018/03/31/
- FlashAlpha — IV Rank vs IV Percentile: https://flashalpha.com/articles/iv-rank-vs-iv-percentile-which-to-use
- FlashAlpha — Yang-Zhang vs Close-to-Close: https://flashalpha.com/articles/yang-zhang-vs-close-to-close-realized-volatility
- FlashAlpha — Realized vs Implied / VRP: https://flashalpha.com/articles/realized-vs-implied-volatility-risk-premium
- FlashAlpha — Term Structure Contango/Backwardation: https://flashalpha.com/articles/volatility-term-structure-contango-backwardation-events
- VolatilityBox — IV Rank vs IV Percentile: https://volatilitybox.com/research/iv-rank-vs-iv-percentile/
- VolatilityBox — Covered Call Strike Selection: https://volatilitybox.com/research/how-to-use-volatility-to-select-covered-call-strikes/
- VolatilityBox — Expected Move in Options: https://volatilitybox.com/research/expected-move-options/
- ORATS — Trading When Implied Is a Specific Amount Over Realized: https://orats.com/blog/trading-when-implied-is-a-specific-amount-over-realized-volatility
- ORATS — How ORATS Removes Earnings Effect from IV: https://orats.com/blog/how-orats-removes-earnings-effect-from-implied-volatility
- ORATS — How ORATS Uses HV Forecasts: https://orats.com/blog/how-to-use-hv-forecasts
- ORATS — Modeling the IV Surface (skew/kurtosis): https://orats.com/blog/modeling-the-implied-volatility-surface-skewness-and-kurtosis
- MenthorQ — NVRP Guide: https://menthorq.com/guide/normalized-volatility-risk-premium-nvrp/
- MenthorQ — From Straddle Price to Expected Move: https://menthorq.com/guide/from-straddle-price-to-expected-move/
- Quantreo — Volatility Estimators (Yang-Zhang): https://docs.quantreo.com/features-engineering/volatility/
- Cboe — BXMVM Methodology: https://cdn.cboe.com/api/global/us_indices/governance/BXMVM_Methodology.pdf
- Cboe — Key Benchmark Indexes (BXM/BXMD/PUT/CMBO): https://www.cboe.com/insights/posts/key-cboe-benchmark-indexes-using-spx-options-offer-strong-risk-adjusted-returns/
- Cboe — How to Right-size Hedges via Beta Weighting with XSP: https://www.cboe.com/insights/posts/how-to-right-size-hedges-via-beta-weighting-with-xsp-options/
- Christensen et al. (2026) — Warp Speed Price Moves (arXiv:2601.08962): https://arxiv.org/html/2601.08962
- Barndorff-Nielsen & Shephard — Threshold Bipower Variation: https://www.sciencedirect.com/science/article/abs/pii/S0304407610001600
- Milian, J.A. (2023) — Efficiency of Weekly Option Prices around Earnings, JRFM 16(5):270: https://www.mdpi.com/1911-8074/16/5/270
- Tastytrade — Expected Move (platform): https://support.tastytrade.com/support/s/solutions/articles/43000435415
- Option Samurai — IV Drop After Earnings: https://optionsamurai.com/blog/implied-volatility-drop-after-earnings/
- Blue Collar Investor — Earnings Reports and Rolling Options: https://www.thebluecollarinvestor.com/earnings-reports-and-rolling-options/
- Blue Collar Investor — CC vs CSP Same Stock (PINS): https://www.thebluecollarinvestor.com/calculating-covered-call-writing-and-cash-secured-put-trades-for-the-same-stock-and-similar-moneyness-2/
- Blue Collar Investor — PMCC LEAPS Strike Selection: https://www.thebluecollarinvestor.com/poor-mans-covered-call-selecting-the-best-leaps-strike/
- Blue Collar Investor / Medium — PMCC Breakeven (IBM): https://medium.com/@alanellmanbci/the-significance-of-breakeven-when-constructing-our-poor-mans-covered-call-pmcc-trades-a-4947e44b2e9a
- OptionsPilot — When to Close a Covered Call Early (50% / 21-DTE): https://optionspilot.app/blog/when-to-close-covered-call-early
- Market Chameleon — NVDA Earnings Implied Moves / IV Crush: https://marketchameleon.com/Overview/NVDA/Earnings/Earnings-Charts/
- OIC — Cash-Secured Put Strategy: https://www.optionseducation.org/strategies/all-strategies/cash-secured-put
- Wikipedia — CBOE S&P 500 PutWrite Index: https://en.wikipedia.org/wiki/CBOE_S%26P_500_PutWrite_Index
- Cboe — Income Generation with BXM/BXMD/PUT/CMBO: https://www.cboe.com/insights/posts/benchmark-indices-series-income-generation-and-smoother-returns-with-cboes-bxm-bxmd-put-and-cmbo-indices/
- Wheel Strategy Substack — CSP Delta: https://wheelstrategy.substack.com/p/cash-secured-put-delta
- The Multiplier Substack — CSP Risk Management: https://themultiplier.substack.com/p/cash-secured-puts-risk-management
- The Option Premium — Capital Efficiency Hybrid (LEAPS/CSP/CC): https://www.theoptionpremium.com/p/capital-efficiency-hybrid-leaps-puts-covered-calls
- The Option Premium — When to Roll the LEAPS: https://www.theoptionpremium.com/p/when-to-roll-leaps-options
- Options Trading IQ — The Wheel Strategy 2026: https://optionstradingiq.com/the-wheel-strategy/
- AllInvestView — CSP Calculator (AROC): https://www.allinvestview.com/cash-secured-put-calculator/
- Fintel — NVDA IV: https://fintel.io/siv/us/nvda
- Days to Expiry — LEAPS Strategy 2026: https://www.daystoexpiry.com/blog/leaps-options-strategy
- TradingBlock — Poor Man's Covered Call: https://www.tradingblock.com/strategies/poor-mans-covered-call-pmcc
- OraniaTech — PMCC Guide: https://oraniatech.com/poor-mans-covered-call-income-with-leaps-pmcc-guide
- journalplus.co — PMCC Strategy Guide: https://journalplus.co/strategies/poor-mans-covered-call/
- Options Jive / tastytrade — Beta-Weighted Delta: https://optionsjive.com/blog/beta-weighted-delta/
- TraderLog — Notional Risk: https://traderlog.io/notional-risk/
- tastytrade — What is Portfolio Margin: https://tastytrade.com/learn/accounts/account-resources/what-is-portfolio-margin-how-it-works/
- Guardfolio — Concentration Risk: https://www.guardfolio.ai/concentration-risk
- fffinstill — HHI & Effective Positions: https://fffinstill.com/learning/concepts/herfindahl-hirschman-index-hhi-effective-positions
- Northstar Risk — Delta Exposure: https://www.northstarrisk.com/delta-exposure
- FINRA — Portfolio Margin FAQ: https://www.finra.org/rules-guidance/key-topics/portfolio-margin/faq
- Ellipsis — The Consensus on Consensus Estimates: https://www.ellipsista.com/insights/the-consensus-on-consensus-estimates
- FactSet — Largest Median Non-GAAP vs GAAP EPS Difference (DJIA): https://insight.factset.com/largest-median-difference-between-non-gaap-eps-and-gaap-eps-for-djia-companies-in-3-years
- FactSet — S&P 500 Earnings Season Update May 8 2026: https://insight.factset.com/sp-500-earnings-season-update-may-8-2026
- FactSet — Estimates Consensus product: https://www.factset.com/marketplace/catalog/product/factset-estimates-consensus
- Seeking Alpha — Forward Non-GAAP P/E Definition: https://help.seekingalpha.com/glossary/forward-non-gaap-price-to-earnings-ratio
- Daloopa — EPS Guidance vs Analyst Consensus: https://daloopa.com/blog/analyst-best-practices/eps-guidance-vs-analyst-consensus
- Fidelity / Refinitiv IBES — Research Firm Description: https://research2.fidelity.com/fidelity/research/reports/release2/Research/RefinitivIBES.asp
- Benzinga API — Consensus Ratings Explained: https://docs.benzinga.com/api-reference/guides/consensus-ratings-explained
- Wikipedia — Book-to-bill ratio: https://en.wikipedia.org/wiki/Book-to-bill_ratio
- Goldman Sachs — Why AI Companies May Invest >$500B in 2026: https://www.goldmansachs.com/insights/articles/why-ai-companies-may-invest-more-than-500-billion-in-2026
- CNBC — AI Memory Sold Out / HBM Price Surge: https://www.cnbc.com/2026/01/10/micron-ai-memory-shortage-hbm-nvidia-samsung.html
- TrendForce — DRAM/HBM Q1 2026 forecasts: https://www.trendforce.com/presscenter/news/20260105-12860.html and https://www.trendforce.com/presscenter/news/20260202-12911.html
- Broadcom — Q2 FY2026 Earnings Release: https://investors.broadcom.com/news-releases/news-release-details/broadcom-inc-announces-second-quarter-fiscal-year-2026-financial
- NVIDIA — Q4 / FY2026 Financial Results: https://nvidianews.nvidia.com/news/nvidia-announces-financial-results-for-fourth-quarter-and-fiscal-2026
- Tom's Hardware — TSMC Wafer Prices +15%/yr: https://www.tomshardware.com/tech-industry/semiconductors/tsmcs-average-wafer-prices-increased-by-over-15-percent-each-year-since-2019-report-suggests-gross-profit-margins-increase-by-3-3x-in-2025-alone-facing-no-real-challengers
- ResearchGate — Analysts' Forecast Dispersion, Bias & Cross-Sectional Returns (#272244135): https://www.researchgate.net/publication/272244135_
