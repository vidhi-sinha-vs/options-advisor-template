# MSFT core-LEAP fundamentals gate — deep research

**Run:** `wf_6a3e16b9-a88` (deep tier, 110 agents, 0 errors)
**Date:** 2026-07-30
**Refresh-by:** 2026-10-28 (approx. FY27 Q1 earnings, +90d)
**Decision it serves:** whether MSFT clears QF-001 (fundamentals-first) so the
Jun-2028 310C — the **only B-007 vol-only-extrinsic PASS in the whole 40-name
universe** on the 2026-07-30 scan (11.38% vs the ≤12% owner parameter) — becomes
a live core-LEAP candidate. Without a fundamentals pass that contract is a
finding, not an entry.

**Stats:** 25 sources fetched · 108 claims extracted · 25 verified (3-vote
adversarial) · **18 confirmed / 7 killed / 0 unadjudicated** · 11 findings after
synthesis · 9 claims dropped on budget.

---

## VERDICT: GATE NOT PASSED — no entry.

| Leg | Verdict | Confidence |
|---|---|---|
| **Growth** | **PASS** | high |
| **Value** | **MARGINAL — and provisional** (see §2) | medium |
| **Quality / capital intensity** | **FAIL** | medium |
| Regulatory / antitrust (2026-28) | **NOT ANSWERED** | — |

It fails on a **different leg than the question anticipated**, and the growth-leg
premise the question was built on turned out to be backwards.

---

## 1. GROWTH — PASS, and it refutes the deceleration premise

Azure **accelerated** through FY2026 rather than decelerating:

| FY26 | Q1 | Q2 (guide) | Q3 | Q4 | FY27 Q1 (guide) |
|---|---|---|---|---|---|
| Azure YoY | 40% (39% cc) | ~37% cc | 40% | **43%** | **~45% cc** |

Full-year Azure **surpassed $100B, +41%**. The FY27 Q1 guide of ~45% cc came in
*above* a ~41.4% StreetAccount consensus. The shape is 40 → 39 → 40 → 43 — choppy,
ending in genuine sequential acceleration, not a decay curve. *(3-0 on each of
three separate claims. Sources: MSFT IR FY26 Q1 and Q4 pages.)*

Management frames the limiter as **supply, not demand**, at both ends of the year:
"demand remains significantly ahead of the capacity we have available" (Q1);
"Demand continues to exceed available supply" (Q4). Corroborated by 31 new
datacenters in Q4 (88 for the year) and a stated plan to roughly double capacity
in two years. *(3-0 ×3.)*

> **Caveat carried from the ISRG precedent:** this is management framing with an
> obvious incentive, and it is unfalsifiable from outside until capacity catches up.

**The concentration crack in an otherwise clean leg.** Commercial RPO is **$678B,
+84% YoY** — but weighted-average duration is **2.3 years**, only **~30%** is
recognizable within 12 months, and the beyond-12-month slice grew **112%** vs 37%
for the near slice. A 2.3-year duration measured from July 2026 centres on roughly
**October 2028 — past a June-2028 expiry.** And **RPO growth ex-OpenAI is only
~25%**, so OpenAI/frontier commitments dominate both the 84% headline and the
long-dated skew. *(3-0.)*

---

## 2. VALUE — MARGINAL, but the label is provisional and the leg is INCOMPLETE

The only surviving multiple: **PEG 1.37** (stockanalysis.com, attributed to S&P
Global Market Intelligence, updated 2026-07-30). That is 0.01 inside the **MRVL
1.38** marginal-pass line from this same screen (COHR 0.86 PASS, ISRG 1.59–2.63
FAIL). *(3-0 on the figure.)*

**What did NOT survive, and why this is weaker than "marginal" sounds:**

- Forward P/E of 23.38 — **refuted 0-3, twice.**
- The claim that 1.37 *maps to* the MARGINAL band — **refuted 0-3.**
- FY2027/FY2028 consensus EPS, FCF yield, any independently reconstructed PEG —
  **none verified.**
- Cross-aggregator variance is real and documented (GuruFocus 1.31).

The ISRG run closed its value leg **deterministically post-run** against dated
consensus with analyst count and price recorded. **That step has not been done for
MSFT.** One secondary aggregator's number, sitting 0.01 from a threshold, is not a
closed value leg.

**And the earnings base underneath it is confirmed distorted.** OpenAI
equity-method losses cut FY26 Q1 net income by **$3.1B** and diluted EPS by
**$0.41**, against **$523M / $0.07** a year earlier — a **~5.9x YoY escalation**,
verbatim from MSFT's own IR page. *(3-0.)* Trailing GAAP EPS is depressed by a
non-operating, non-cash line, so trailing P/E is overstated and any PEG built on
trailing growth is unreliable **in both directions**. The distortion is
compounding, not stable.

---

## 3. QUALITY / CAPITAL INTENSITY — FAIL (the decisive leg)

**The depreciation wave is still building into the expiry, not peaking before it.**

CFO, FY26 Q4: *"Roughly two-thirds of our CapEx was for short-lived assets,
primarily CPUs and GPUs"* — against **$41B** of Q4 capex. Equipment lives run
~3–6 years. With FY27 capex guided **above $50B per quarter** and growing YoY, a
rising base of short-life silicon placed in service across CY2025–CY2027 produces
a depreciation stream **still accumulating in FY2028**. *(3-0 on the two-thirds
split and the useful-life extension; the peak-timing conclusion is arithmetic
inference, NOT a sourced schedule.)*

**The useful-life extension is an earnings-quality flag, not a cushion.** MSFT
extended datacenter/office **building** lives 15 → 25 years effective FY27, but
states it has *"minimal benefit to FY27 operating income"*; the larger effect is a
**capex reclassification** from finance to operating leases — which is what cut
guided CY2026 capex from ~$190B to ~$175B **with no change to actual spending.**
Two consequences: FY26/FY27 capex comparisons are **not like-for-like**, and
because the extension hits *buildings* while two-thirds of capex is *short-life
silicon*, **it does not blunt the wave that matters for 2028.** *(3-0 ×3, merged.)*

**FCF already inflected inside FY2026:**

| | FY26 Q1 | FY26 Q4 |
|---|---|---|
| Operating cash flow | $45.1B (+32%) | $55.4B (+30%) |
| Capex | $34.9B | $41B (incl. $5.6B finance leases) |
| capex / OCF | **77.4%** | **74.0%** |
| Free cash flow | $25.7B (**+33% YoY**) | **$19.6B (falling)** |

MSFT attributes the Q4 FCF decline explicitly to *"higher capital expenditures."*
Still FCF-positive — the finding is **direction and inflection, not distress.**
*(3-0 ×2.)*

**Margins are already compressing, before the bulk of the depreciation arrives.**
Overall gross margin decreased and Microsoft Cloud gross margin fell to **68%**,
both attributed by MSFT directly to *"scaling our AI infrastructure."* This is in
the reported numbers, not a forecast. *(3-0.)*

---

## 4. OPENAI ECONOMICS — deteriorated on every dimension asked about

From Microsoft's own 2026-04-27 announcement *(3-0 on each of three terms)*:

- *"Microsoft's license will now be **non-exclusive**"* (runs through 2032,
  replacing the AGI-triggered cutoff).
- *"OpenAI can now serve all its products to customers across **any cloud
  provider**."*
- Revenue share continues through 2030 at the same percentage but **"subject to a
  total cap"**; Microsoft no longer pays a revenue share to OpenAI.

Microsoft retains a 4-month first-mover window for frontier releases on Azure, and
OpenAI committed incremental Azure purchases. Secondary reporting puts the cap near
$38B at ~20% — **secondary only, not verified.**

**Structural read:** Microsoft keeps the capex obligation and the escalating loss
share, **loses the exclusivity, and caps the upside** — while OpenAI commitments
are simultaneously the dominant driver of the RPO growth carrying the growth leg.

---

## 5. NOT ANSWERED — regulatory / antitrust

Zero claims surfaced or survived. **This is an absence of findings, not a finding
of absence** — structurally identical to the ISRG run's unverified competition leg.
EU/US cloud-bundling and Teams matters, AI regulation with 2027–28 compliance
dates, and residual OpenAI governance terms were all in scope and produced nothing
verifiable. **Treat as unexamined.** The only confirmed dated milestones sit
*outside* a June-2028 expiry (rev-share cap through 2030, IP license through 2032)
or have already landed (non-exclusivity, April 2026).

---

## 6. Caveats

**Source-base limits.** FY2026 Q4 printed **2026-07-29, one day before this run**,
so every Q4 figure comes from the earnings release, IR page and call transcript —
**the FY2026 10-K is almost certainly unfiled.** All Q4-based conclusions,
especially capex/FCF and useful-life, must be re-tested against the 10-K PP&E and
lease notes. Two transcript-derived findings rest on a **syndicated rendering
(Investing.com)** rather than Microsoft's own transcript; both were corroborated
across outlets, but the ISRG precedent shows syndicated transcripts do produce
figure-level errors.

**REFUTED — do not cite.** Seven claims killed 0-3: FY26 Q1 RPO figures ($392B /
+51% / ~2yr / largely recognizable inside 24 months); the $4.1B OpenAI other-income
loss; the Oct-2025 $250B Azure commitment framing; the "15–20 yr long-lived / ~2 yr
short-lived" useful-life characterization; the ~$175B FY27 capex paired with Q4
OCF/FCF as one composite; the 23.38 forward P/E (twice); and the PEG-1.37 →
MARGINAL band mapping.

**Quality FAIL rests on partial evidence.** Four named sub-tests verified
(capex/OCF, capex-vs-FCF trend, useful-life extension, short-life asset mix);
**three did not** — ROIC vs WACC, buyback/dilution, and any absolute D&A or
capex-to-depreciation-gap figure. Every sub-test that *did* verify points the same
direction, which is why FAIL is called at medium rather than low confidence — but
the decisive conclusion is **reasoned, not quoted.**

**Microsoft AI revenue run-rate:** requested, **zero claims survived.** Not
reported here at any confidence.

**Scope.** Research synthesis applying the repo's QF-001 screen to public filings.
Not personalized investment advice, not a recommendation, not a trade instruction.
**The LEAP mechanics leg was not evaluated here at all** — a fundamentals result
alone has never been sufficient for entry in this framework.

---

## 7. Open questions (what would close the gate)

1. **Absolute D&A trajectory FY2027–FY2028, and where it peaks relative to June
   2028.** The whole quality verdict turns on this. The FY2026 10-K PP&E note plus
   the accumulated-depreciation split between the 25-yr building pool and the 3–6 yr
   equipment pool would close it deterministically.
2. **FY2027/FY2028 consensus EPS, forward P/E, FCF yield** — and does a PEG rebuilt
   on those, with the OpenAI equity-method drag isolated out of the earnings base,
   still sit at or below 1.38? Until closed the way ISRG §4 was closed, the value
   leg is provisional.
3. **MSFT AI revenue run-rate, and the OpenAI-vs-third-party split of the $678B
   RPO.** Ex-OpenAI RPO growth is only ~25% vs the 84% headline — making
   concentration the single largest unexamined risk to the leg that otherwise passes.
4. **Any antitrust/regulatory event dated inside 2026–2028.** Entire sub-question
   returned nothing verifiable.
5. **Does ROIC still exceed WACC** once the CY2025–27 capex base is fully in the
   invested-capital denominator and its depreciation in the numerator? The cleanest
   single test of whether the buildout creates or destroys value across the LEAP's life.

---

## 8. Sources (primary first)

- MSFT IR — FY26 Q4 earnings: https://www.microsoft.com/en-us/investor/events/fy-2026/earnings-fy-2026-q4
- MSFT IR — FY26 Q1 performance: https://www.microsoft.com/en-us/investor/earnings/fy-2026-q1/performance
- MSFT IR — FY26 Q1 earnings: https://www.microsoft.com/en-us/investor/events/fy-2026/earnings-fy-2026-q1
- Microsoft blog, 2026-04-27, OpenAI partnership: https://blogs.microsoft.com/blog/2026/04/27/the-next-phase-of-the-microsoft-openai-partnership/
- FY26 Q4 call transcript (syndicated): https://www.investing.com/news/transcripts/earnings-call-transcript-microsoft-q4-2026-beats-forecasts-stock-jumps-8-93CH-4822020
- stockanalysis.com MSFT statistics: https://stockanalysis.com/stocks/msft/statistics/
- Forbes 2026-04-27 (OpenAI exclusivity/rev-share): https://www.forbes.com/sites/aliciapark/2026/04/27/openai-and-microsoft-end-exclusive-partnership-and-revenue-sharing/
- FactSet — hyperscaler external financing as capex outruns cash flow: https://insight.factset.com/hyperscalers-tap-external-financing-as-ai-capex-outruns-cash-flow
- Computerworld — FTC antitrust investigation into MSFT cloud/AI: https://www.computerworld.com/article/3614495/ftc-opens-antitrust-investigation-into-microsofts-cloud-ai-and-cybersecurity-practices.html
- The Register — server life extension precedent: https://www.theregister.com/2022/08/02/microsoft_server_life_extension/

*(25 sources fetched in total; full per-agent record in the run journal.)*
