# CBRS (Cerebras Systems) — fundamentals pass, 2026-07-25

> **Refresh-by: 2026-10-23** (run 2026-07-25, +90d — quarter-snapshot fundamentals — the next print supersedes this).
> Past this date the conclusions are a BET, not a verified finding:
> re-run or re-verify before letting them gate a decision.
> _Added 2026-07-29, audit F-A15 — 0 of 13 reports carried any expiry._

**Run:** deep-research harness, lite tier (run `wf_cf241d54-c04`; 57 agents, 14 sources fetched, 66 claims extracted, top 12 adversarially verified 3-vote → 7 confirmed / 5 killed).
**Decision served:** gate a CBRS entry — own-worthy (CSP/share-accumulation eligible) and/or LEAP-eligible — under the fundamentals-first framework (forward-PE/PEG undervaluation, quality, known-risk transparency).

## Verdict

**INCOMPLETE — not passed, not failed.** The growth leg is verified and strong; the supply-chain risk is verified and material. But the VALUE gate could not be computed (no market cap / forward P/S survived verification), and every claim quantifying customer concentration was killed in adversarial verification. Under the never-guess-data rule, CBRS **cannot be cleared own-worthy or LEAP-eligible from this pass** — the gate stays closed pending a follow-up on four narrow questions (below). This is a data-gap verdict, not a thesis rejection.

## Verified findings

| # | Leg | Finding | Conf. | Vote |
|---|-----|---------|-------|------|
| 1 | GROWTH | Q1 2026 (qtr ended 3/31/26, first public report; IPO Nasdaq 2026-05-14): GAAP revenue **$193.4M +94% YoY**; core $191.3M +92% YoY, +12% seq. Mix: hardware $110.6M, cloud/services $82.8M (**+178% YoY** — services growing far faster). Gross margin **44.6%**; net loss narrowed to $14.0M from $23.9M. | high | 3-0 |
| 2 | GROWTH/QUALITY | RPO backlog **$25.0B** at 3/31/26, dominated by the **OpenAI Master Relationship Agreement** (750MW committed + 1.25GW optional through 2030; secondary sources put OpenAI at >$20B ≈ 80% of RPO). **Back-loaded: only ~16% recognizable in first 24 months**, ~45% in months 25–48 — headline backlog materially overstates near-term revenue. | high | 3-0 |
| 3 | VALUE (input only) | FY2026 core revenue guidance **$855–865M, ~69% YoY** at midpoint. One outlet called it "soft"; shares reportedly dropped >10% on the release. **The gate itself is uncomputable**: no verified market cap, share count, forward P/S, or NVDA/AMD peer multiples; loss-making → no P/E or PEG by construction. | high | 3-0 |
| 4 | RISKS | Wafer production **single-sourced at TSMC on a single node (5nm, WSE-3)**; TSMC actively converting 5nm → 3nm for NVIDIA — CBRS competes with NVDA for its own fab capacity and faces a forced node migration. No WSE-4 migration as of 2026-07. Caveat: S-1 risk language dates to the 2024 filing carried into the 2026 listing. | med-high | 3-0 |
| 5 | QUALITY (negative) | **No customer-concentration quantification survived**: all five claims (OpenAI 63% of Q1, G42 85%→24%, MBZUAI 62% of 2025, CFIUS-halted-IPO narrative, related-party linkage) refuted 0-3 or 1-2. Only the structural signal stands: ~80% of RPO is one counterparty (OpenAI). True figures must come from the 10-Q concentration footnote directly (SEC direct fetch was 403-blocked this run). | high (that data is NOT established) | 0-3/1-2 (killed) |

## Killed claims (do not cite)

- "OpenAI = 63% of Q1 2026 revenue" (0-3) · "G42 fell 85%→24%" (1-2) · "MBZUAI = 62% of 2025 revenue" (0-3) · "First IPO attempt halted by CFIUS" (0-3) · "Risk-factor names related-party linkage among OpenAI/G42/MBZUAI" (0-3)

## Open questions (the follow-up pass)

1. Current market cap + forward P/S on the $855–865M guide vs NVDA/AMD — the actual VALUE computation.
2. True concentration percentages (OpenAI / G42 / MBZUAI, revenue + receivables) from the 10-Q footnote; any disclosed related-party ties.
3. IPO lockup schedule + expiry date(s) after the 2026-05-14 listing, float size, Form 4 insider selling. (Public only ~10 weeks at run date — a standard 180-day lockup would land ~Nov 2026, **unverified**.)
4. Cash, burn, and share-count change since IPO — can the 750MW OpenAI buildout be funded without heavy dilution?

## Sources (primary)

- [Q1 2026 press release, GlobeNewswire 2026-06-23](https://www.globenewswire.com/news-release/2026/06/23/3316476/0/en/cerebras-systems-announces-strong-first-quarter-2026-results.html)
- [10-Q summary, StockTitan](https://www.stocktitan.net/sec-filings/CBRS/10-q-cerebras-systems-inc-quarterly-earnings-report-b983ccd1c124.html) · [10-Q, SEC EDGAR](https://www.sec.gov/Archives/edgar/data/0002021728/000162828026044981/cbrs-20260331.htm) (direct fetch 403-blocked; verified via convergent secondary summaries)
- [S-1, SEC EDGAR](https://www.sec.gov/Archives/edgar/data/2021728/000162828024041596/cerebras-sx1.htm)

*Full agent-level transcript: session workflow `wf_cf241d54-c04`. All figures as of the 2026-06-23 report for the quarter ended 2026-03-31; price-sensitive inputs must be taken fresh at gate time.*

---

## Post-print addendum — 2026-08-13 (deterministic value-leg CLOSE, Q2-2026 printed 8/12 AMC)

The 7/25 run's INCOMPLETE verdict hinged on an uncomputable value gate (no verified market cap / P-S).
Both inputs now exist (stockanalysis.com, 11 analysts, 8/13 11:28 ET, spot 225.99 −13.8% post-print):

- **Market cap $53.77B verified** (237.56M shares out). TTM revenue $680.67M → **P/S (ttm) ~79x**.
- Q2 print: GAAP revenue MISS with a $450.5M quarterly GAAP loss; core cloud revenue +287% YoY;
  FY26 guidance RAISED; backlog $25.4B (the ~80%-OpenAI concentration from the 7/25 run still applies);
  management talks tripling 2027 revenue. Consensus: FY26 revenue $864M (+69.5%), FY27 $2.90B (+236%);
  FY26 EPS **−0.94** (still loss-making), FY27 EPS **+0.97** (first positive year). FY26 FCF est −$1.69B.

**Value-leg close on the pinned ladder: FAIL-AS-CONSTRUCTED.** PEG requires forward EPS growth off a
positive base; the FY26 base is negative, so PEG is **undefined** — and pricing the first-ever positive
year directly gives 225.99/0.97 = **233x FY27 earnings**. Forward P/S: 62x FY26, 18.5x FY27 — and the
18.5x is real only if the +236% consensus materializes. No construction reaches the 1.6 line.

Verdict: the value leg is now CLOSED (not incomplete): **cannot pass today**. Per §4l (pass|marginal
only), CBRS stays barred from recovery-watch and LEAP/wheel eligibility. Re-look trigger: a positive-
EPS base year plus a computable PEG — realistically the FY27 prints, not a price level. The 7/25 run's
growth-leg strength stands; this is a valuation/construction bar, not a growth refutation.
