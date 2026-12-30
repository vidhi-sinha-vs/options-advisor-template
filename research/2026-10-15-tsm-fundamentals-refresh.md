# TSM fundamentals refresh — 2026-10-15 (post Q3 2026 print)

**Run:** wf_6043d6c8-c03 (lite tier, 52 agents, 0 errors; 9 sources fetched, 40 claims extracted, 12 verified 3-vote: **11 confirmed / 1 killed / 0 unadjudicated**; synthesis not degraded).
**Decision served:** whether TSM is eligible for a core-LEAP re-entry (deep-ITM 18–36 month call) in the week of 2026-10-19. Scope = growth + value legs only (quality leg closed 2026-08-04, risk leg characterized 2026-08-13 — out of scope).
**Refresh-by: 2027-01-14** for the growth leg (the Q4 print lands ~mid-January 2027); **value leg Refresh-by 2026-11-15** — its inputs are a single-aggregator deterministic close (below), not harness-verified.

## Verdict

**GROWTH PASS (decisive, strengthened) · VALUE PASS on the deterministic close — STRONG-PASS ZONE on every construction, NOT harness-verified · TRIPWIRES: not answered (no verified claim either way).**

Gate reading (system layer, not run output): the fundamentals-first leg for a core-LEAP re-entry is **open** on growth and value. Entry still gates on B-007 (vol-only extrinsic ≤12% on the target contract), the 0.75–0.85 band (0.90 extension labelled), the IVP soft preference, the LEAP sleeve cap, the L3 one-new-semis-trade line, and a written invalidation — none of which this run touches.

## Growth leg — PASS [3-0 ×11 merged; SEC 6-K release + presentation + call transcript]
- Q3 2026 revenue **NT$1,494.24B / US$46.72B, +41.2% YoY, +16.2% QoQ (USD)**; +50.9% / +17.6% in NT$. Cleared the top of the July guide (US$44.6–45.8B) by ~US$0.9B (~2%); CFO: "above the high end." (The US$45.41B figure circulating is analyst consensus, not guidance.)
- Gross margin **66.4%**, inside the 65–67% Q3 guide, **−130bp QoQ** from 67.7%, CFO attribution: 2nm ramp dilution. Operating margin **58.7%** vs 56–58% guide. Net margin 51.1%. Diluted EPS NT$29.43 / **US$4.60 per ADR**, +68.7% YoY. Node mix: 2nm 8%, 3nm 33%, 5nm 28%, 7nm 10% → advanced nodes 79%.
- Q4 2026 guide: revenue **US$52.3–54.3B (+11.9% to +16.2% QoQ; midpoint +14.1%)**, GM 65–67%, operating margin **56.5–58.5%** (floor and ceiling each +50bp vs the Q3 guide), at 31.8 NT$/US$. A near-duplicate claim stating the midpoint uplift as "about 13%" was killed 0-3 (arithmetic).
- Full-year 2026 USD revenue growth guide **RAISED to "around 44%"** (slide 10) from "slightly above 40%" in July (itself raised from ~30%). Sanity check: Q1–Q3 actuals + Q4 midpoint ≈ 1.43–1.44× 2025 revenue.
- Overseas-fab dilution: the written release names no margin drivers and does not mention it; the 2nm attribution is transcript-sourced (investing.com page, ~5% truncated).

## Value leg — PASS on the DETERMINISTIC CLOSE (advisor arithmetic, single aggregator, NOT adversarially verified)
The harness produced **zero surviving value claims** (lite tier; both consensus fetches fell under the budget). Closed the same evening by the 7/17 method:
- Source: stockanalysis.com/stocks/tsm/forecast (as of 2026-10-15; TWD basis; 27 analysts for FY2026). FY2025 EPS 66.25 → **FY2026 111.50 (+68.3%)** → **FY2027 147.34 (+32.15%)** (FY2027 from the summary card, not the Pro-gated table column). FY2026 revenue 5.56T (+45.9%); FY2027 7.51T (+35.1%). Site forward P/E 24.29 at a 418.04 intraday price. MarketBeat's forecast page carried no consensus EPS (only a 33.0 trailing P/E) — no second aggregator available.
- Per-ADR conversion (1 ADR = 5 ordinary shares; 31.8 NT$/US$ = TSMC's Q4 guide rate): FY2026 **US$17.53**, FY2027 **US$23.17**. At the 10/15 ADR close **409.71**: fwd P/E **23.4× FY2026**, **17.7× FY2027**.
- PEG on the ladder (fail >1.6 / marginal ~1.38 / strong-pass ≤0.86):

| Construction | P/E | Growth | PEG | Read |
|---|---|---|---|---|
| Pinned next-FY (FY26 P/E ÷ FY26 growth) | 23.4 | 68.3% | **0.34** | strong-pass |
| FY+2-forward (FY27 P/E ÷ FY27 growth) | 17.7 | 32.2% | **0.55** | strong-pass |
| Same-year (FY26 P/E ÷ FY27 growth) | 23.4 | 32.2% | **0.73** | strong-pass |

- Sensitivity: an FX bracket of 31.0–32.5 moves the P/E by ±2.5%; the 7/17 read was PEG ~0.6–1.0 at ~$245 — the stock is +67% since, and FY26 EPS consensus has risen with it. The FY2026 growth rate (+68%) is a trough-to-peak step; the FY+2 construction (0.55) is the more honest line and still clears 0.86 by a wide margin.
- Caveats carried from 7/17: adjusted-vs-IFRS basis gap small; consensus is an aggregator figure, not filing-grade; this close is **not** a harness verdict and must be labelled so at any decision point.

## New tripwires — NOT ANSWERED
No verified claim on (a) top-customer concentration disclosure changes, (b) Taiwan-risk events since 2026-08-13, (c) a 2026 capex guide change since July. The fetched filing excerpts contain **no 2026 capex figure**; the transcript Q&A (where capex / AI-demand duration commentary lives) was truncated at 100,000 of 105,081 characters. Treat all three as **unexamined this cycle**, not cleared.

## Killed claims (never reuse)
- "Q4 midpoint ~13% above Q3" — 0-3 (correct figure +14.1%).

## Run caveats (verbatim themes)
Value leg entirely missing from the harness; July guide baselines are secondary-sourced; the "65–67% 2H26 guide" label is shorthand (filings carry a Q3 guide and a Q4 guide, both 65–67%); several verifiers used small-model extractions of EDGAR rather than raw greps (negative claims are extraction-based); the operating-margin guide rests on the filings alone; the ADR price assumption (~$405–415) is 10/15 — any later P/E must use a fresh price.

## Open questions (carry to the next run)
1. Post-print FY2026/FY2027 consensus from a **second** named aggregator with analyst counts (closes the single-source caveat on the value leg).
2. Did management change or reiterate the 2026 capex guide; 2027 capex / CoWoS / N2 / overseas-capacity commentary.
3. Any change in customer-concentration disclosure; any Taiwan-risk event since 2026-08-13.
4. AI-accelerator demand duration and the 2027 overseas-fab GM dilution path (previously 2–3pt).

## Sources (quality as graded by the run)
- SEC 6-K release a3q26e_withguidancexfinal.htm — primary
- SEC 6-K presentation a3q26presentatione.htm — primary
- investing.com earnings-call transcript (truncated ~5%) — secondary
- finance.biggo.com TW:2330 2026-10-15 — secondary
- fool.com Q3 2026 call transcript — secondary (tripwire angle, 0 surviving claims)
- marketbeat.com Erste FY2026 estimate alert — secondary (0 surviving claims)
- stockanalysis.com/stocks/tsm (+ /forecast) — secondary (value angle: 0 surviving harness claims; used for the deterministic close above)
- benzinga.com transcript — graded unreliable

## Value-leg re-close 2026-11-09 (advisor deterministic close, TWO named aggregators — still not harness-verified)
- Yahoo Finance analysis page (read 2026-11-09 ~12:25 PST, USD per ADR, 11–13 analysts): FY2026 EPS 17.50 (+64.4%), FY2027 EPS 23.39 (+33.6%); trend rising — FY2027 was 21.28 ninety days ago.
- stockanalysis.com forecast (updated 2026-11-04, TWD, 21–40 analysts): FY2026 EPS 110.63 (+67.0%), FY2027 149.53 (+35.2%) → per ADR at 31.8 NT$/US$: 17.39 / 23.51 — agrees with Yahoo within 1%, which closes the 10/15 single-source caveat.
- ADR 392.65 (11/09 ~12:25 PST): forward P/E 22.4 on FY2026 EPS, 16.8 on FY2027 EPS.
| Construction | P/E | Growth | PEG | Read |
|---|---|---|---|---|
| Pinned next-FY (FY26 P/E ÷ FY26 growth) | 22.4 | 64.4% | 0.35 | strong-pass |
| FY+2-forward (FY27 P/E ÷ FY27 growth) | 16.8 | 33.6% | 0.50 | strong-pass |
| Same-year (FY26 P/E ÷ FY27 growth) | 22.4 | 33.6% | 0.67 | strong-pass |
- Value leg Refresh-by moved to **2027-01-14** (aligned with the growth leg; the Q4 print re-opens both). A lite harness run launched for a full refresh on 2026-11-09 was STOPPED within minutes once the 10/15 refresh was found to be in date — no result from it.
