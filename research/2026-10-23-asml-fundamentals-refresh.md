# ASML fundamentals refresh — 2026-10-23 (post Q3 2026 print, reported 2026-10-14)

**Run:** wf_c9a6f3e6-39f (lite tier, 54 agents, 0 errors; 3 angles, 8 fetches, 12 claims verified 3-vote: **11 confirmed / 1 killed / 0 unadjudicated**; synthesis not degraded).
**Decision served:** whether a staged share campaign's leg 1 (fundamentals, Share-Path Checklist) re-closes PASS with a fresh Refresh-by after the 10/14 print — the prior verdict (research/2026-09-01-asml-fundamentals.md) expired 2026-10-15 — and whether a hold-with-reason on a fired price-invalidation line survives a fundamentals re-read under the share-exit rule (guardrail 4: expired = unknown).
**Refresh-by: 2027-01-29** (the Q4 2026 print, ~1/28 ESTIMATE in the earnings calendar — the print is the hard trigger). **Value leg: re-close at any tranche** — its inputs are a single-aggregator deterministic close (below), not harness-verified.

## Verdict

**GROWTH PASS (decisive, strengthened) · VALUE PASS on the deterministic close (all three constructions under 1.38; two of three under 0.86 — NOT harness-verified) · QUALITY carried from 2026-09-01, supplemented by primary-source buyback execution + aggregator TTM figures (not adversarially verified) · TRIPWIRE #1 (memory softening) NOT ANSWERED this cycle · TRIPWIRE #2 (2028 capacity) MOVED IN THE CAMPAIGN'S FAVOUR · RISK: unexamined beyond one secondary China figure.**

Gate reading (system layer, not run output): leg 1 of the Share-Path Checklist re-closes **PASS** on growth + value with the same shape as the 2026-09-01 verdict (quality partial, risk partial). Nothing in the verified set contradicts a hold-with-reason on a fired price-invalidation line: no growth deceleration, no margin break (GM rose 54.0 → 57.5%), no FCF sign change observable, no customer loss, and the cycle framing is "supply short of demand through 2028". A fired line stays a no-averaging-down line; a new tranche needs the support leg (FAIL while spot sits under a written line) and its price trigger (tracks the 50-day, 1723 on 10/23), not this report.

## Growth leg — PASS [3-0 ×11 merged; SEC 6-K press release + 6-K presentation, both primary]
- Q3 2026 net sales **EUR 11,662M** (record; "towards the high end" of the EUR 11–12B guide per the CEO), **gross margin 57.5%** (Q2 54.0%; above the 55–57% Q3 guide and the 54–56% FY framing), net income **EUR 4,960M**, basic EPS **EUR 12.95**. Systems sold: 113 new + 8 used. Caveat (secondary): net income includes roughly EUR 0.5B from a Mistral AI revaluation gain; one secondary source reports the ADR fell ~3% on a narrow revenue miss vs consensus.
- Q4 2026 guide **EUR 14.2–15.2B** (Installed Base Management ~EUR 3.7B) at **~57% GM**. FY2026 guide **EUR 44–45B at ~56% GM** — the floor of the prior EUR 43–45B range lifted by EUR 1B and GM at the top of the prior 54–56% band. (The prior baseline was confirmed via secondary coverage of the Q2 print + the repo's 9/01 verdict, not re-fetched from ASML's Q2 release.)
- **2027 framing:** no numeric 2027 outlook; longer-term views deferred to the **Capital Markets Day 2027-06-10**. CEO verbatim: "we now expect that our supply as currently planned for both 2027 and 2028 will not fully meet the demand of our customers." Order-book momentum "increasing quarter on quarter"; some customers want to place orders for 2029–2030. No bookings or backlog figure disclosed. "Not a flat/declining 2027" is an INFERENCE from demand-exceeds-planned-supply plus the +30% 2027 capacity plan — not a stated forecast.

## Tripwires
- **#1 memory softening — NOT ANSWERED.** Memory share of Q3 system sales is on slide 10 as a chart with no figures in the filing extract; the press release carries no memory/DRAM/HBM statement (advisor fetch of the 6-K release 10/23 confirms "not present"). Neither triggered nor cleared — the call transcript (Seeking Alpha 403'd the harness) is the next source.
- **#2 2028 capacity — FAVOURABLE.** Primary: "we are investigating ways to increase capacity for 2028 beyond the 30% increase we previously communicated" (the 30% = 2026 low-NA EUV + DUV immersion capacity +30% in 2027; a further +30% for 2028 under study, footnote 2). Under investigation, not committed; some 2029–2030 interest may be reservation behaviour (analyst caveat, secondary).

## Quality leg — CARRIED from 2026-09-01, with two supplements (NOT adversarially verified)
- Primary (6-K press release, advisor fetch 10/23): "In the third quarter, we purchased around **EUR 4.1 billion** worth of shares under the current 2026–2028 buyback program (shares)" (the EUR 12B program — ~34% executed in one quarter). End-Q3 cash + short-term investments **EUR 12,735M**. No FCF or net-cash line in the release.
- Aggregator (stockanalysis.com statistics, last updated 10/23): FCF TTM $23.71B (FCF margin 53.6%), net cash $12.28B (total debt $2.24B), gross margin 54.34% / operating 38.55% / net 34.14% (GAAP TTM — the QF-056 margins already on the roster), shares −1.34% YoY, buyback yield 1.34%. Single source, labelled.

## Value leg — PASS on the DETERMINISTIC CLOSE (advisor arithmetic, single aggregator, NOT adversarially verified)
The harness produced zero surviving value claims (consensus fetches fell under the lite budget). Closed by the 7/17 method:
- Source: stockanalysis.com/stocks/asml/forecast, forecast data updated **2026-10-17** (post-print), 34 analysts on the FY2026 table / 41 in the S&P Global consensus. EUR basis: FY2025 EPS 24.71 → **FY2026 41.21 (+66.8%)** → **FY2027 55.93 (+35.7%)**; revenue FY2026 44.47B (+36.1%), FY2027 57.21B (+28.7%). Both EPS estimates ROSE since 9/01 (38.19 / 51.69) while the ADR fell ~5%.
- ADR price **$1,572.06** (10/23 13:15 EDT). Site forward P/E 34.08 (forecast page) and 24.96 (statistics page) reconcile to the FY2026 and FY2027 constructions at a EUR/USD of ~1.12 (ratio check: 24.96 × 55.93/41.21 = 33.9 ≈ 34.08), so no separate FX input is needed.

| Construction | P/E | Growth | PEG | Read (LEAP ladder fail >1.6 / marginal ~1.38 / strong ≤0.86; SHARE line fail >2.0 / marginal 1.6–2.0) |
|---|---|---|---|---|
| FY26 P/E ÷ FY26 growth | 34.1 | 66.8% | **0.51** | strong-pass |
| FY27 P/E ÷ FY27 growth | 25.0 | 35.7% | **0.70** | strong-pass |
| FY26 P/E ÷ FY27 growth | 34.1 | 35.7% | **0.95** | pass (just over the 0.86 strong line) |

- Caveats carried: adjusted-vs-IFRS basis gap small (SBC ~1% of revenue); consensus is an aggregator figure, not filing-grade; the FY26 +66.8% step is a trough-to-peak year — the FY27-on-FY27 construction (0.70) is the honest line and clears 0.86.

## Risk leg — UNEXAMINED this cycle (one secondary figure)
- China: one secondary aggregator (aiweekly.co 10/15, citing SCMP) puts China at **23% of Q3 machine sales** with the full-year share near 20% — consistent with the 9/01 CFO framing (~20% FY26), NOT harness-verified; "China" has zero occurrences in the 6-K presentation. No export-control / MATCH Act / High-NA update surfaced. The three open facets from 9/01 (concentration figure, MATCH odds, shippable baseline) stay open.

## Killed claims (never reuse)
- A composite Q3 claim carrying "operating margin 44.4%" and "net system sales EUR 8.4B" — **0-3**. The sales / GM / net-income parts are confirmed elsewhere; the operating-margin and system-sales figures are NOT verified — do not cite them.

## Run caveats
Transcript not reached (403); the presentation's end-use chart carries no extractable figures; the prior-guide baseline is secondary-sourced; value and quality legs are advisor closes outside the verified set; the China figure is secondary.

## Open questions (carry to the next run)
1. Q3 memory share of system sales + management's memory/HBM demand language (Tripwire #1) — from the call transcript or the Q3 statutory interim report.
2. Q3 free cash flow and net cash from the interim report / 20-F cash-flow statement (closes the quality leg on primary sources).
3. A second named aggregator for the post-print FY26/FY27 consensus (closes the single-source caveat on value).
4. China share from a primary surface; any MATCH Act movement; High-NA shipment count.
5. The Capital Markets Day 2027-06-10 longer-term framing (first numeric 2027+ view).

## Sources (quality as graded by the run)
- SEC 6-K press release pressreleasefinancialresul.htm (2026-10-14) — primary
- SEC 6-K presentation a2026_10x14xpresentation.htm (2026-10-14) — primary
- investing.com / eeNews Q2 2026 print coverage (prior-guide baseline) — secondary
- investinglive, MarketBeat/Quartr call coverage, beancount.io (2027–2030 demand language) — secondary
- aiweekly.co 2026-10-15 citing SCMP (China 23%) — secondary
- stockanalysis.com/stocks/asml (forecast + statistics, 10/17–10/23) — aggregator; used for the deterministic value close and the quality supplement, outside the verified set
- Seeking Alpha transcript — not reachable (HTTP 403)

## Addendum — targeted follow-up on the call transcript and cash-flow slide (2026-10-23 PM, lite run wf_e99b89cf-eb4, 54 agents, 0 errors; 12 confirmed / 0 killed / 0 unadjudicated; **synthesis DEGRADED** — reconstructed by the advisor from the verified layer, every line below traces to a vote)

**Decision served:** close Tripwire #1 (memory softening) and stamp the QUALITY leg on primary cash-flow figures.

### Tripwire #1 — NOT TRIGGERED (mix basis, one quarter)
- **Q3 2026 net system sales by end-use: logic 54% / memory 46%** — CFO Dassen's prepared remarks, fool.com transcript [3-0] and investing.com transcript [3-0], the same sentence in both. Q2 2026 was 51/49 (Webull Q2 transcript, verifier cross-check) → memory share −3 points QoQ.
- Context for the line: the 9/01 verdict framed the tripwire against a 27–34% memory mix in prior fiscal years; 46% sits far above that baseline at a record-sales quarter. A 3-point dip inside a +EUR 1B guide raise is not softening.
- **2027 framing (CFO, Q&A to Goldman's Duval, fool.com) [3-0, medium]:** "when we look at 2027, memory comes close"; "memory is getting closer to logic, but logic remains very, very important"; "logic will outweigh memory in the total book of business for next year." Memory is guided to approach, not overtake, logic — not a demand collapse. WebFetch summaries, not raw text.
- Absence findings [3-0 ×3, 2-1 ×2]: the press release, the 6-K presentation text (slide 10 chart has no values) and the investing.com page carry no end-use split, no DRAM/HBM demand statement, no EUV/DUV split, no China % and no High-NA count. The split exists ONLY in the transcripts.
- Standing order unchanged: re-read at every print; the next observable is the Q4 print (~1/28 est.).

### Quality leg — STAMPED on primary cash-flow figures (with a caveat)
- **Q3 2026 free cash flow EUR 11,351M** = operating inflow EUR 11,798M less capex EUR 447M — 6-K presentation slide 16 [3-0, primary, high]; CFO on the call: "free cash flow in Q3 was €11.4 billion" [3-0 via transcript]. Quarter-end liquidity (equivalents plus short-term investments) rose to EUR 12,735M from EUR 7,582M a quarter earlier [3-0]. About EUR 4.1B repurchased in Q3 under the 2026–28 program [3-0].
- **Caveat carried (not harness-verified):** the FCF series is lumpy — Q3'25 244 / Q4'25 10,940 / Q1'26 (2,608) / Q2'26 1,317 / Q3'26 11,351 — and a verifier's cross-check (Hargreaves Lansdown, secondary) attributes the jump to customer prepayments: non-current contract liabilities rose from ~EUR 3.57B to ~9.30B QoQ. Nine-month FCF ≈ EUR 10.1B on ~EUR 32B of sales is the through-line to use; the single-quarter figure overstates run-rate cash generation.
- Not found anywhere primary: gross debt / net debt, the 2026 capex guide, any buyback-pace comment.

### Risk leg — still secondary only
- China "about 20% of business" (investing.com page narrative, secondary, inside a 2-1 claim); EUV growth ">45%" / non-EUV "~20%" are 2026 product-line expectations from the same page, not Q3 actuals. A Benzinga transcript summary (search-returned, page 403) gives net system sales EUR 8.4B (EUV 4.1 / non-EUV 4.3) — **unverified; the same 8.4B figure sat inside the composite claim killed 0-3 in the morning run — do not reuse until a primary surface shows it.** High-NA shipment count: not found.

### Gate effect
Leg 1 verdict unchanged — PASS, now with Tripwire #1 NOT TRIGGERED and the quality leg on primary cash figures. No change to the support leg or any price trigger. Refresh-by unchanged **2027-01-29**.

### Sources (this run)
- SEC 6-K presentation a2026_10x14xpresentation.htm (slide 16 cash flow) — primary
- SEC 6-K press release / mfn.se mirror — primary (absence findings)
- fool.com Q3 2026 call transcript (2026-10-14) — secondary, management's words
- investing.com transcripts ×2 — secondary
- Webull Q2 2026 transcript (verifier cross-check for the 51/49 baseline) — secondary
- Hargreaves Lansdown results note (prepayment attribution) — secondary, not verified
- Benzinga transcript — HTTP 403, search summary only

## Value-leg re-close 2026-11-09 (advisor deterministic close, TWO named aggregators — not harness-verified)
- Yahoo Finance (EUR, 24–27 analysts, read 2026-11-09 ~12:35 PST): FY2026 EPS 41.41 (+67.6%), FY2027 56.43 (+36.3%); trend rising — FY2027 was 51.09 ninety days ago.
- stockanalysis.com (EUR financials, updated 2026-10-16): FY2026 41.33 (+67.3%), FY2027 56.22 (+36.0%) — agrees with Yahoo within 0.4%, closing the 10/23 single-source caveat. Its forward P/E 32.9 for FY2026 at the USD price 1,524.47 implies about 1.12 USD per EUR.
| Construction | P/E | Growth | PEG | Read |
|---|---|---|---|---|
| Pinned next-FY (FY26 P/E ÷ FY26 growth) | 32.9 | 67.6% | 0.49 | pass |
| FY+2-forward (FY27 P/E ÷ FY27 growth) | 24.1 | 36.3% | 0.66 | pass |
| Same-year (FY26 P/E ÷ FY27 growth) | 32.9 | 36.3% | 0.91 | pass |
- Against the share ladder (fail above 2.0, marginal 1.6–2.0) every construction passes. Value refresh-by stays 2027-01-29 with the growth leg.

## Exit-rule tripwires (lines drafted by the advisor from this file's figures; they take effect once the user ratifies them — share-exit-rule guardrail 1; a HIT = fundamentals re-read against these lines + no averaging down -> recorded ruling per QF-047; standing order: re-read at every print)
1. GROWTH DECELERATION: FY2026 net-sales guide cut below EUR 44B, or Q4 2026 net sales printed below the EUR 14.2B guide floor, or management describing 2027 as flat-to-down (the 10/14 statement is that planned 2027–2028 supply will not meet demand). Surface: each print.
2. MARGIN BREAK: gross margin under 54% (the Q2 2026 trough; Q3 57.5%, Q4 guide ~57%). Surface: each print.
3. CYCLE / MIX: memory's share of system sales overtaking logic for two quarters (the existing thesis tripwire #1 — 46/54 in Q3), or a new export restriction removing DUV immersion sales to China (23% of Q3 machine sales). Surface: print / regulatory notice.
4. CASH RETURN: the 2026–28 EUR 12B buyback paused, or nine-month free cash flow turning negative (through-line ~EUR 10.1B). Surface: print / notice.
5. CUSTOMER: a top customer (TSMC, Samsung, Intel, SK hynix, Micron) announcing a quantified EUV capex cut or High-NA deferral. Surface: issuer notice.
Edits are the user's at any time.
