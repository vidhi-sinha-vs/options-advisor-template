# NET (Cloudflare) — post-Q3-2026-print fundamentals refresh, for an accept-vs-buyback decision on a deep-ITM covered call

**Run:** 2026-11-11, lite tier — wf_85db8b40-e75 (53 agents, 0 errors, 3-vote adversarial verify; 10 sources fetched, 49 claims extracted, 12 verified, 12 confirmed, 0 killed, 0 unadjudicated; synthesis intact).
**Decision served:** for a holder of long-held shares under a deep-ITM short covered call — keep accepting assignment vs pay the remaining time value to buy the call back at spot ~323 (a buyback beats accepting only if the stock finishes above the crossover price = strike + credit + buyback cost); secondarily whether to write a near-dated call on uncovered shares.
**Refresh-by: 2027-02-05** (the Q4 print, ~early February, is the hard trigger; also refresh on any 10-Q disclosure of a convert change). Supersedes research/2026-10-06-net-fundamentals.md (Q2 figures, refresh-by 10/30 expired).

## Verdict by leg (the framework's ladder; value re-closed deterministically below)

| Leg | Verdict | Basis |
|---|---|---|
| Growth durability | **PASS — stronger than 10/06 (acceleration)** | 3-0 x4: Q3 rev $782.5M +39% YoY vs the +31% / $736-737M bar; ~+12.4% sequential vs the ~+5.8% bar; cRPO +37% (from +35%); Q4 guided $845-846M (~+38%); FY26 raised to $2,963-2,964M / $1.35 non-GAAP EPS |
| Value (PEG ladder, pinned construction) | **FAIL — decisive** (improved from 6.5 to ~4.8 on the price fall and the estimate lift, still 3x the fail line) | deterministic close on post-print consensus, below |
| Quality | **WEAK / FLAGGED — unchanged to slightly worse** | 3-0 x2: GAAP op loss $(67.9)M (-8.7%) widened from $(37.5)M; SBC + payroll tax ~22% of revenue (from ~20%); restructuring $11.0M in Q3 / $161.7M YTD (tailing); FCF margin 10% (from 13%) on capex +44% while OCF rose to $215.4M; non-GAAP diluted shares +0.4% YoY, GAAP weighted +2.2% |
| Balance sheet (net cash vs converts) | **NOT COVERED** | no verified claim; the 10-Q was not among the verified sources |
| AI monetization (Workers AI / agentic / pay-per-crawl) | **NOT COVERED** | no verified claim |
| Attribution of the +35% post-print move | **NOT COVERED** (secondary only) | a Needham target raise 240 -> 285 appears in the fetched-but-unverified pool; no verified attribution |

**What this means for the decision (readout, no edge claim):** the one leg the 10/06 run named as the reason to hold (growth) got stronger, not weaker; the value leg still fails decisively at 323; quality did not improve. The post-print Street average target is 341 and the median 350 — where a buyback's crossover price sits at or above those targets, the consensus view, taken at face value, does not pay for the buyback. Nothing here overturns an accept lean; the growth acceleration is the one fact that argues the other way, and it is already in the price (+35% in four sessions).

## Verified findings (3-0 unless stated; primary = SEC 8-K Ex. 99.1 acc. 0001477333-26-000060 and the cloudflare.net release, both 2026-11-05)
1. Q3-2026 revenue $782.5M, +39% YoY (vs $562.0M); ~+12.4% sequential vs Q2's $696.1M (computed from the two releases, not stated); "fastest revenue growth in nearly four years" (CEO quote in the release). Pre-print consensus ~revenue of about 738.3 million (Street estimate, public figure) is secondary (ppc.land / 247wallst / finviz, not opened) — a ~6% beat.
2. Q4-2026 guide: revenue $845.0-846.0M (~+38% YoY computed), non-GAAP op income $156-157M, non-GAAP EPS $0.43 on ~379M weighted shares. FY2026 guide raised to $2,963-2,964M revenue, $462-463M non-GAAP op income, $1.35 non-GAAP EPS on ~376M shares (prior $2.864-2.870B / $1.25-1.26 per secondary coverage). No FY27 commentary in the verified set.
3. Current RPO +37% YoY (from +35% in Q2). The release carries no RPO dollar amount, no DBNR, no large-customer count; unverified secondary summaries cite total RPO ~$2.88B (+34%), DBNR 122%, 5,006 large customers — LOW confidence, not verified.
4. GAAP op loss $(67.9)M (-8.7%) vs non-GAAP op income $137.1M (17.5%); SBC + payroll tax $174.1M (22.25% of revenue); restructuring $11.0M Q3 / $161.7M nine months; nine-month GAAP op loss $(335.6)M (-15.8%).
5. FCF $82.1M (10.5%, company rounds to 10%) vs $75.0M (13%) a year earlier; OCF $215.4M vs $167.1M; capex $121.8M vs $84.6M (+44%); capitalized software $11.5M vs $7.5M. Non-GAAP diluted shares 376.5M vs 375.1M (+0.4%); GAAP weighted 357.1M vs 349.3M (+2.2%).
6. Value bound from the run (medium, derived): FY26 guide $1.35 at ~323 = ~239x; the ladder cannot reach 1.6 on any plausible FY27 growth.

## Deterministic close — value ladder (advisor, 2026-11-11 ~11:30 PST; stockanalysis.com forecast page read at 13:22 EST, price shown 320.85; closed at spot 323.525)
Construction pinned (value-ladder-params): forward P/E on next-FY consensus EPS ÷ consensus forward EPS growth; fail 1.6, marginal 1.38; share_fail_line 2.0.
- FY27 construction (pinned): 323.525 / 1.85 (FY27 EPS, +36.75%) = fwd P/E 174.9 ÷ 36.75 = **PEG 4.76**
- FY26 construction: 323.525 / 1.35 (31 analysts, +45.42%) = 239.6 ÷ 45.42 = **PEG 5.28**
- Consensus revenue FY26 $2.97B (+36.8%), FY27 $3.91B (+31.7%). Price targets (S&P Global, 35 analysts): average $341.09, median $350, high $430, low $190; rating Buy.
- **Verdict: DECISIVE FAIL on every construction** (10/06: 6.5 / 7.9). The improvement is price (356 -> 323) plus the estimate lift (FY27 EPS 1.68 -> 1.85). Calibration: COHR 0.86 pass / MRVL 1.38 marginal / ISRG 1.6-2.6 fail / FTNT ~3 fail.

## Killed claims
None (0 of 12). Five claims were budget-dropped before verification (not killed, not confirmed).

## Caveats (from the run)
Nine-month and prior-year comparatives are read from the Q3 exhibit; the Q2 FCF margin (13.6%) and prior-guide figures come from the 10/06 run and secondary coverage; the sequential and Q4 YoY rates are computed, not stated; the 10-Q and the call transcript (fool.com was fetched but its claims did not survive the budget) are absent from the verified set, so balance-sheet detail, AI commentary and FY27 color are missing. Spot and the +35% move were task-supplied.

## Open questions (carry to the next refresh)
1. Net cash vs the $3.53B converts at 9/30 (10-Q) — any structure change.
2. AI revenue contribution / pay-per-crawl / named deals on the Q3 call; management's own attribution of the acceleration.
3. Sell-side attribution of the +35% move and any target changes bearing on a buyback breakeven (Needham 285 is in the unverified pool).
4. DBNR and large-customer count from the supplemental / 10-Q.

## Technicals at research time (descriptive, B-015, no edge claim; scan 11/11 ~09:00 PST)
Spot 322.05 at the scan; regime plain uptrend (+1.0% vs SMA50 318.8; SMA200 ~262 est.); 20-session return -0.7% (the move retraced the post-10/09 fall: 360.9 high -> 238.9 on 11/05 -> 323); RSI ~55; ATM IV 64% (scan) / 61% IV30 (MC, IVP 53) vs RV30 ~79 / RV12m ~76 (VRP12 -12.5 raw, -5.1 ex-print).
