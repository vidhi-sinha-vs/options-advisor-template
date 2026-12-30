# NET (Cloudflare) — Fundamentals for a HOLD-vs-RELEASE decision on long-held shares under deep-ITM covered calls

**Run:** 2026-10-06, lite tier — wf_8bc70ff7-4dd (53 agents, 0 errors, 3-vote adversarial verify; 45 claims extracted, 12 verified, 8 confirmed, 4 killed, 0 unadjudicated).
**Decision served:** close-or-accept on deep-ITM short covered calls before the Q3 print on **2026-10-29** — for a holder of long-held shares, accept assignment (and possibly re-buy post-print) vs closing the calls to keep the shares. Spot ~356-358 at research time (delayed), at the all-time closing high (359.49 on 10/05).
**Refresh-by: 2026-10-30** — every figure is from the Q2-2026 filings (8/06) and is superseded by the 10/29 print.

## Verdict by leg

| Leg | Verdict | Basis |
|---|---|---|
| Growth durability | **PASS — decisive** | 3-0 x3 on SEC 8-K/10-Q: Q2 rev $696.1M +36% (accelerating from +34%), cRPO +35%, FY26 guide raised |
| Value (the framework's PEG ladder) | **FAIL — decisive** | deterministic close below: PEG 6.5 (FY27 construction) / 7.9 (FY26) vs fail line 1.6 |
| Quality | **WEAK / FLAGGED** | GAAP op loss -29.6% in Q2 (incl. $150.7M restructuring; ~-8% ex-charge); SBC+payroll tax ~20% of revenue; FCF margin 13.6% TTM |
| Risk: print bar | **OPEN** | Q3 guide +31% YoY / +5.8% sequential is the bar; a print at or under guide = visible deceleration |
| Risk: competitive / AI monetization / compression precedents | **NOT COVERED** | zero surviving claims — unresearched, not cleared |

**What this means for the decision:** the fundamentals do not justify paying time value to KEEP exposure at an all-time high in a name whose value leg fails the ladder by 4x; they are consistent with accepting assignment and treating any re-buy as a fresh, post-print decision. They do not, by themselves, say sell any uncapped shares — this run gated the release question, not a full exit. Growth is the one leg that argues for holding, and it is the one the 10/29 print tests directly.

## Verified findings (harness; sources in `research/.runs/` checkpoint and below)

1. **Growth intact into the print — 3-0 (x3).** Q2-2026 (reported 8/06) revenue $696.1M, +36% YoY (35.9% vs $512.3M), up from Q1's $639.8M +34%; H1 $1,335.8M +34.8%; current RPO +35%. Secondary corroboration (not fetched as primary): NRR 120% (+2 pts seq, +6 YoY), 4,698 large customers (+27%), ~4.6% revenue beat. Sources: SEC 8-K Ex. 99.1 (q226exhibit991.htm), 10-Q (cloud-20260630.htm), Q1 8-K.
2. **Guidance raised — 3-0 (x2).** FY26 revenue $2,864-2,870M (from $2,805-2,813M), non-GAAP op income $443-445M, non-GAAP EPS $1.25-1.26 on ~374M shares. Q3 guide $736-737M revenue, $0.34 EPS → ~+5.8% sequential, ~+31% YoY (Q3-2025 base recalled, not fetched). Cloudflare habitually guides under actuals; a 32-34% print is in-pattern, at-or-under guide is a deceleration.
3. **GAAP vs non-GAAP gap is wide — 3-0 (x3).** Q2 GAAP op loss $205.7M (-29.6% of revenue) incl. $150.7M restructuring (May-7 plan, ~20% headcount, up to ~$165M); non-GAAP op income $96.1M (13.8%). GAAP net loss $170.0M ($0.48/sh) vs $50.4M a year earlier; H1 GAAP op loss $267.7M, net loss $192.9M. Q1: GAAP op loss $62.0M vs non-GAAP income $73.1M. SBC + employer payroll tax $127.5M Q1 (19.9%) / $140.6M Q2 (20.2%). Ex-restructuring Q2 GAAP op margin still ≈ -8%. (Competing SBC figures $163.3M/$281.2M were KILLED on labeling grounds.)
4. **Value fails the ladder (derived; the run bounded it, the close below pins it).**
5. **Operating signals corroborated inside 3-0 verifications (medium):** NRR re-accelerating, large-customer growth +27%, beat vs consensus — the "decelerating NRR" bear leg is not supported by the latest print.

## Deterministic closes (2026-10-06 fetches; stockanalysis.com forecast + statistics, Yahoo Finance analysis; spot 355.61)

**Value — the pinned ladder (0.86 PASS / 1.38 MARGINAL / 1.6+ FAIL; construction = forward P/E on next-FY consensus EPS ÷ consensus forward EPS growth):**
- FY27 construction (pinned): 355.61 / 1.68 (33 analysts; range 1.39-1.98) = fwd P/E 211.7 ÷ 32.69% = **PEG 6.5**
- FY26 construction: 355.61 / 1.26 (32 analysts) = 282.2 ÷ 35.82% = **PEG 7.9**
- Site PEG 4.89; forward P/E 240.9; P/S 50.5; P/FCF 371.
- **Verdict: DECISIVE FAIL on every construction** — no straddle to report. Calibration: COHR 0.86 pass / MRVL 1.38 marginal / ISRG 1.6-2.6 fail / FTNT 2.86-3.03 fail → NET 6.5 is the worst value reading of any gated name. Consensus revenue FY27 $3.70B +28.7%; average price target 338.71 (-4.8% vs spot; range 160-405, 34 analysts).

**Quality residuals:**
- Dilution: shares 356.08M, **+2.02% YoY** (SBC-funded; no net buyback).
- Balance sheet: cash $4.16B, debt $3.53B (converts), **net cash $633M** — thin for a $127B market cap.
- Cash generation: TTM FCF $341.9M, **FCF margin 13.6%**; OCF $633M; GAAP op margin -7.8%; TTM net income -$206M.
- Short interest 2.4% of float; employees 5,156 (post-cut).

## Killed claims (0-3 / 1-2)
- SBC $163.3M Q2 / $281.2M H1 (mislabeled 10-Q line) — 0-3.
- Q1-2026 revenue as the "latest printed baseline" — 0-3 (stale: Q2 had printed).
- FY26 guide $2,805-2,813M as current — 0-3 (superseded by the Q2 raise).
- GAAP gap claim with H1 SBC $268.1M — 1-2 (labeling).

## Caveats (from the run)
Figures are Q2 (8/06) and are superseded 10/29; the Q3-2025 base was recalled not fetched; "raised" rests on secondary sources for the prior guide (the killed stale claim agrees); SBC lines include employer payroll tax; the PEG was bounded by the run and pinned by the advisor's deterministic close above; FCF / net cash / dilution / AI monetization / competitive bear case / compression precedents were NOT covered by surviving claims — the quality/risk residuals above are single-source site figures, not harness-verified.

## Open questions
1. Primary-source evidence of Workers AI / agentic-web revenue contribution, or still pre-monetization?
2. Remaining restructuring cash cost after 6/30/2026; convert maturities through early 2027?
3. How have high-multiple software names repriced on a Q3 print that met but did not beat guide at an all-time high?
4. Post-print: re-close growth and the ladder on the 10/29 figures before any re-buy decision.

## Technicals at research time (descriptive, B-015 — no threshold, no edge claim)
Spot 356.14; SMA20 340.3 (+4.7%), SMA50 311.5 (+14.3%), SMA200 236.8 (+50.4%); RSI14 62; 5d +1.1%, 20d +25.3%, 60d +32.1%, 120d +87.3%, 252d +61.1%; 20d low 306.5, 60d low 262; 20d avg volume 3.16M vs 60d 3.38M (run not on expanding volume). Last four prints: reaction-day -1.1% / -2.3% / +3.3% / -2.9%; five-day -6.6% / +11.0% / -19.6% / +12.9%. ATM IV 0.70 → 1σ to 10/29 ≈ 62 pts (17.5%), to 11/20 ≈ 87 pts.
