# TSM risk-leg close — lite run, 2026-08-13

**Run:** wf_b374b7a2-fc6 (lite tier: 3 angles, 13 sources fetched, 60 claims extracted, 12 verified
3-vote → 10 confirmed / 2 killed; 56 agents). **Decision served:** the QF-001 risk-leg gate for a
Dec-2028 deep-ITM TSM LEAP (28-month window). Value + growth legs passed 7/17 (wf_bfe2e918-b15) and
were deliberately out of scope.

## Verdict: risk leg does NOT close on this run — 1 PASS, 2 UNRESOLVED

| Item | Verdict | Confidence |
|---|---|---|
| 1. Customer concentration | **PASS with watch** | high |
| 2. Economic profit through the capex cycle | **UNRESOLVED** | — |
| 3. Taiwan-risk handicapping | **UNRESOLVED** (quantitative) / framing CLOSED | high on framing |

## Findings (all vote-verified)

**1a. Aggregate concentration is rising (3-0, primary).** Top-10 customers = 70% (2023) → 76% (2024)
→ 78% (2025) of net revenue. Verbatim from the 2025 Form 20-F risk factors (investor.tsmc.com PDF;
cross-filing consistency check against the FY2024 20-F matched on overlapping years).

**1b. But single-name risk is rotating, not compounding (3-0 / 2-1 / 3-0, primary).** Largest
customer fell 25% → 22% → 19% while #2 rose 11% → 12% → 17%; top-2 combined ~flat (~36%). Note
38(b)(2) Customer A/B dollar figures extracted from the SEC EDGAR filing directly (one verifier ran
pdftotext on the 20-F). Identities (NVIDIA supplanting Apple as #1) are press inference (CNBC Jan-2026,
TechPowerUp), not filing disclosure. The 2-1 split existed because secondary summaries had hallucinated
the letter assignments — the direct filing fetch settled it.

**1c. No confirmed displacement event before end-2028 (3-0 on framing; companion claim KILLED).**
Current reporting frames TSMC as dominant with Intel Foundry an *unconfirmed* second-source hedge
(18A yield ~85% vs TSMC N2 ~90% reported). The widely-circulated Intel design-win list (AMD, NVIDIA,
OpenAI, Microsoft, Apple) was REFUTED 1-2 — unconfirmed by any named party. Single blog-quality
source on the framing claim → medium confidence; watch item, not a threat with a date.

**2. Capex step-change confirmed; return-dilution math did NOT survive (3-0 on the guide; companion
NT trajectory KILLED 1-2).** 2025 actual capex ~US$40.6bn; 20-F guide US$52–56bn for 2026; verifiers
note guidance was subsequently RAISED to US$60–64bn at the Q2-2026 call (the 20-F figure is stale).
Nothing on ROIC vs WACC, CFO-quantified overseas-fab/N2 GM dilution, or depreciation-vs-revenue
survived. NOTE: the 7/17 run separately verified CFO-quantified N2-ramp GM dilution ~3–4pts from
Q3-2026 (structural) — that prior verified datum still stands; this run neither confirmed nor
contradicted it.

**3a. Institutional severity framing CLOSED (3-0, primary CSIS).** CSIS "First Battle of the Next
War" (24 wargame iterations): invasion repelled in most scenarios, but Taiwan's economy devastated
REGARDLESS of military outcome; the chip industry flagged as damaged beyond repair. For a TSM LEAP,
the invasion tail is **near-total loss even in the "win" branch** — the position's tail is not a
market-risk tail.

**3b. Probability is institutionally un-estimable; 2027 sits inside the window (3-0, primary CSIS).**
CSIS "Lights Out" (blockade) explicitly refuses point-probability placement (Adm. Swift: "not
useful"); 2027 is Xi's reported PLA *readiness* benchmark, not a predicted action date — and it sits
inside the Dec-2028 holding window. **No insurance or hedging mechanism surfaced in any surviving
claim — position sizing is the only mitigation on the table.**

**3c. NOT closed:** fraction of TSMC capacity (total and ≤3nm) outside Taiwan today / committed by
end-2028; whether N2/A16 stay Taiwan-only through the window (Arizona Fab 21 phases, Kumamoto,
Dresden progress).

## Killed claims
- Multi-year NT capex trajectory NT$949.8B/956.0B/1,272.4B (refuted 1-2 — figure conflicts).
- Intel Foundry design-win list AMD/NVIDIA/OpenAI/Microsoft/Apple (refuted 1-2 — unconfirmed reports).

## Caveats
- CSIS wargames date to 2023 (invasion) / ~2025 (blockade); they model military-economic outcomes,
  not TSM equity outcomes.
- The oft-cited "~2-3%/yr overseas-fab GM dilution" CFO guidance was NOT verified here — do not use
  without sourcing.
- kad8.com (Intel framing) is a blog-quality aggregator.

## Open questions (the follow-up that would close the gate)
1. ROIC vs WACC today + direction through 2028 given $52–64bn capex; exact CFO margin-dilution
   quantifications from the Q2-2026 call. *(Deterministically fetchable: transcript + stockanalysis
   ROIC read — no new harness run needed.)*
2. Capacity share outside Taiwan (total / ≤3nm) today and committed by end-2028; N2/A16 geography.
   *(Fetchable from TSMC IR / fab announcements.)*
3. A confirmed (not rumored) pre-2028 concentration event on the NVIDIA book — none exists today.
4. Any hedge for cross-strait tail — none surfaced; sizing is the mitigation.

**Refresh-by: 2026-11-13** (or at the ~10/16 print if it re-guides capex/margins).

---

## Same-day deterministic follow-up — 2026-08-13 (the two fetches; closes items 2 and 3-quant)

### Item 2: Economic profit — CLOSED, PASS

- **ROIC 54.61% vs WACC 11.01%** — a ~44-point positive spread (stockanalysis.com/stocks/TSM/statistics,
  8/13; single-aggregator source, so label medium-high, but the spread is so wide that no plausible
  methodology difference flips the sign). ROE 39.97%, TTM capex $46.4B, TTM GM 64.23%.
- **CFO dilution quantifications VERIFIED against the Q2-2026 transcript** (Wendell Huang, 7/16 call,
  fool.com transcript): overseas fabs dilute GM "2%-3% in the early stages" widening to "3%-4% in the
  latter stages"; the "steep ramp-up of our 2nm" dilutes GM "about 3-4 percentage points in the second
  half of the year" (consistent with the 7/17 run's verified fact). Capex guide confirmed $60-64bn.
  FY26 revenue guide "slightly above 40%"; **Q3 GM guided 65-67% — record-level margins WHILE absorbing
  both dilutions.**
- Depreciation-vs-revenue: not discussed on the Q2 call — residual soft item, direction implied by the
  GM guide.
- **Read:** the capex supercycle is margin-dilutive at the edge (2-4pts, CFO-quantified) but nowhere
  near return-destroying — invested capital earns ~5x its cost. Economic profit through the window: PASS.

### Item 3 (quantitative): capacity geography — CLOSED as a characterization, not a pass

- **Leading-edge stays Taiwan-concentrated through the Dec-2028 window.** N2 ramps in Hsinchu/Kaohsiung
  (Taiwan) 2025-26; **A16 mass production 2H-2026 in Taiwan** (tweaktown). Arizona Fab 21: P1 (N4) in
  HVM; **P2 mass production pulled UP to 2H-2027** (Focus Taiwan, Wei quote, 1/15/2026); P3 "reportedly"
  pulled to 2027 eyeing 2nm/A16 (TrendForce 9/30/2025, unconfirmed); the April-2025 plan had 2nm/1.6nm
  Arizona module production "not expected till 2029" (Electronics Weekly).
- **Wei's "~30% of 2nm-and-more-advanced capacity in Arizona" is an end-state after GigaFab-cluster
  completion (~$165B program) — it does NOT arrive inside the LEAP window.** Kumamoto/Dresden are
  mature/specialty nodes, not leading-edge.
- **Read:** within the holding window, the geographic diversification that would blunt the Taiwan tail
  does not materially exist. Combined with the CSIS framing (severity ~total, probability un-estimable,
  no hedge), item 3 resolves to: **an irreducible tail managed ONLY by position size** — a sizing
  constraint for the user's conviction ruling, not a researchable pass/fail.

### Risk-leg roll-up (final)
| Item | Verdict |
|---|---|
| Customer concentration | PASS with watch (NVDA-for-AAPL rotation; no confirmed displacement event) |
| Economic profit | **PASS** (ROIC>>WACC; dilutions CFO-quantified and absorbed in record-margin guides) |
| Taiwan risk | **Characterized, irreducible** — sizing is the only mitigation; the user's call |

**The researchable content of the risk leg is DONE.** Remaining before entry: the user's conviction + sizing
ruling with the Taiwan tail stated, written invalidation, decision-time B-007/IVP on live quotes.

Sources: stockanalysis.com TSM statistics; fool.com Q2-2026 TSM transcript (7/16); focustaiwan.tw
202601150025; trendforce.com 9/30/2025 Arizona P3; tweaktown A16 timeline; electronicsweekly.com
4/2025 GigaFab cluster; finance.yahoo.com "TSMC to build 30% of its 2nm..." (Wei statement).
