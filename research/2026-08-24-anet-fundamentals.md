# ANET (Arista Networks) — Fundamentals for a Core-LEAP Entry (QF-001)

**Runs:** 2026-08-24, lite tier x2 — wf_52afb060-ed0 (fundamentals, 55 agents) + wf_9f652eec-367 (competitive leg, 57 agents); both 0 errors, 3-vote adversarial verify.
**Decision served:** open or keep closed the QF-001 fundamentals-first gate for a deep-ITM 18-36mo single-contract ANET LEAP + own-worthy/wheel declaration. Spot 187.71 at close of research (live, 8/24 ~3:25pm ET).
**Refresh-by: 2026-11-04** (pre next print, est. early Nov — confirm the date before any event-gated action).

## Verdict by leg

| Leg | Verdict | Basis |
|---|---|---|
| Growth durability | **PASS — decisive** | verified 3-0 across four merged claims, SEC-anchored |
| Value (PEG ladder) | **MARGINAL** | deterministic close, constructions 1.20 / 1.43 / 1.83 straddle the 1.38 line |
| Quality (deterministic residuals) | **PASS-with-flag** | no dilution, no debt, huge FCF; ROIC construction-sensitive |
| Risk: concentration | **CLOSED — high and rising (42% top-2), sizing input** | direct 10-K read |
| Risk: competitive | **CLOSED — not broken; bundle-capture caps growth share** | second lite run, see below |

**GATE NOT CLOSED.** Growth is the strongest single leg of any name gated this quarter; value is MRVL-grade marginal; the risk leg never closed. Own-worthy NOT declared — the user's ruling.

## Verified findings (harness, all sources in run checkpoint `research/.runs/anet-*.verified.json`)

1. **Q2-2026 print (8/4): clean beat, 3-0.** Revenue $3.036B (+37.7% YoY, +12.1% QoQ, first $3B quarter); non-GAAP EPS $1.02 (+39.7% YoY) vs own $0.88 guide; non-GAAP op margin 49.9%. Figures verified against the SEC 8-K exhibit, not just media. (A variant claiming $3.008B/"$2.83B consensus beat" was REFUTED 0-3 — the beat is vs company guidance; no sourced consensus figure survived.)
2. **Growth accelerating, 3-0:** FY26 guide raised third time this year to $12.6B (~40%), from $10.5B Analyst-Day → $11.5B May → $12.6B Aug; actuals 20% (2024) → 29% (2025) → guided 40% (2026). Q3 guided ~$3.3B, 48-49% op margin, $1.06-1.08 EPS; AI-Fabrics goal >=$3.5B.
3. **Record forward-demand, 3-0/3-0/2-1:** deferred revenue $6.866B (verified to the dollar vs balance sheet); non-cancellable purchase commitments $9.7B (vs $3.6B a year ago; 10-Q verbatim); deferred as % of 2025 revenue ~29% vs the 16% 2016 "Cloud Super Cycle" peak (company-attributed framing, the 2-1 vote); $8.4B contract-liability future revenue, 91% recognized within two years — inside the LEAP horizon. CFO caveat: commitment growth partly reflects component-securing at 52-week TSMC lead times, not pure demand.
4. **Margin quality mixed, 3-0:** GM 63.4%, down 220bps YoY on hyperscaler mix/discounting + supply-chain cost; CFO explicitly declined to attribute the sequential +100bps to pricing power (tariff refund + mix). Margin strength is opex leverage (49.9% op margin), not gross-margin pricing power.

## Deterministic closes (2026-08-24 fetches, stockanalysis.com / S&P Global, spot 187.71)

**Value — the ladder (0.86 PASS / 1.38 MARGINAL / 1.6+ FAIL):**
- FY26 construction: 187.71 / 4.11 EPS (24 analysts, +38.02%) = fwd P/E 45.67 → **PEG 1.20**
- FY27 construction: 187.71 / 5.16 EPS (+25.45%) = fwd P/E 36.38 → **PEG 1.43**
- Site construction (trailing-based): **PEG 1.83**
- **Verdict MARGINAL**: no construction reaches pass; the two forward constructions bracket the 1.38 line; the least generous crosses 1.6. **Load-bearing input: FY27 consensus deceleration to +25.5%** — the record backlog (91% recognized <2yr) is the argument consensus is low, but that is judgment, not computation. 3Y consensus: revenue +29.7%/yr, EPS +28.9%/yr.

**Quality residuals:**
- Dilution: NEGATIVE — shares −0.26% YoY (real net buyback, 0.26% buyback yield).
- Balance sheet: zero debt, $13.34B net cash (no per-share figure here - see fact body), current ratio 2.96, Altman Z 14.22.
- Cash generation: TTM FCF $5.16B, FCF margin 48.9% (vs COHR's −$638M burn — the sector contrast).
- ROIC: site prints 284.77% vs WACC 13.13% — the spread is real at any construction, but 284% is an artifact of tiny invested capital (no debt, cash-heavy); ROCE 26.9% / ROE 31.5% are the sober versions. Single-source, construction-sensitive — labeled.

## OPEN ITEMS (risk leg — zero verified claims; required before full gate closure)

1. **Customer concentration — CLOSED 2026-08-24 (same-day filing read).** FY2025 10-K (filed 2026-02-17, anet-20251231.htm) verbatim: two end customers each >10% of revenue in each of the last three years — one at 16% / 15% / 21% and the other at **26% / 20% / 18%** of total revenue for 2025 / 2024 / 2023. Top-2 combined: **42% of FY2025 revenue** (35% 2024, 39% 2023), and the larger customer is RISING (18→20→26) with the AI ramp. Top-2 resellers = 52% of accounts receivable at 2025-12-31. The Q2-2026 10-Q (anet-20260630.htm) repeats only the annual figures — **no 1H-2026 period percentages are disclosed**, so 42% stands as the latest filing-grade number. NOTE: the filings never name the customers; the Microsoft/Meta identification is industry-consensus attribution, not filing-grade, and which is which is not filing-derivable. ASSESSMENT: top-2 concentration HIGHER than TSM's (~36%) and rising; one buyer = ~quarter of revenue; pairs with the verified CFO hyperscaler-discounting margin note. Like the TSM Taiwan tail: an irreducible structural exposure where SIZING is the mitigation — a sizing input, not an auto-disqualifier; whether it passes is the user's risk judgment.
2. **Competitive position — CLOSED 2026-08-24 (second lite run, wf_9f652eec-367, 57 agents). Verdict: thesis NOT broken — greenfield capture, not displacement — but NVIDIA bundle economics caps Arista's share of incremental AI spend.**
   - **NVIDIA is now #1 in datacenter Ethernet by revenue** (IDC 1Q26: $2.1B, 21.5% segment share, +192.7% YoY vs Arista's +37.3%; Arista $2.2B, 20.7% — essentially tied in absolute terms). Mechanism verified: Spectrum-X sells as a GPU-cluster bundle (switches + BlueField DPUs + LinkX cables), 3-0. The allocation-leverage inference (GPUs conditioned on networking attach) is NOT verified — bundling is documented, coercion is not.
   - **No displacement at a named account survived verification.** The "Meta/Google moving away from Arista" story was REFUTED 0-3. The two marquee NVIDIA wins — Meta FBOSS/Minipack3N and Oracle Vera Rubin — are verified design-ins/greenfield (3-0), and Meta's Minipack line was already whitebox/non-EOS territory.
   - **Category tailwind favors Arista**: Ethernet passed two-thirds of AI back-end switch sales in 3Q25, from under half a year earlier (Dell'Oro, 3-0) — InfiniBand losing to Arista's technology. And Dell'Oro named Accton, Arista, Cisco the top share GAINERS in AI back-end Ethernet 3Q25 (2-1, medium — Arista rising, Cisco a co-gainer not a share donor; Arista 3rd for FY2025 with AI revenue partly deferred).
   - **The unresolved risk is the CONVERGENCE with the concentration leg**: whether greenfield Spectrum-X capture at Meta/Oracle becomes de facto displacement in the top-2 customers' (42% of revenue) next capex cycle. Unanswerable on today's record. Microsoft SONiC trajectory: zero surviving claims — open by nature.
   - Caveats: IDC (all DC Ethernet) vs Dell'Oro (AI back-end) segment definitions differ — "NVIDIA #1" and "Arista gaining" coexist without contradiction; freshest verified data is 1Q26 (1-2 quarters stale in a market where NVIDIA went <4% to 21.5% in ~2 years); quarter-level share sequencing outside the confirmed claims is unreliable (two such claims refuted).
3. **Purchase-commitment double edge**: $9.7B non-cancellable commitments = inventory/write-down risk if AI capex digests in 2027. Flagged by the run's own coverage assessment.
4. No sourced analyst-consensus *quarterly* beat figure survived (media consensus numbers refuted) — treat "beat consensus" claims about this print with suspicion.

## Overlays that survive any closure
- [[semis-decyclical-thesis]] cycle position; ANET beta 1.61; RSI ~51 mid-range; −10.7% off the 8/13 high 210.50; strong_uptrend regime.
- B-007 preview from 8/24 scan: 0.75-0.85 band ZERO passers at scan IV (~50); an entry likely needs the extended 0.87-0.90 band (the conditional extension, labeled) + live quotes at decision time.
- Check sleeve headroom before a single-contract deep-ITM entry; cluster assignment (ai-networking vs ai-optics-network) to be ruled at entry per book-risk-params.
- No income play meanwhile: VRP −3.9 (underpaid).
