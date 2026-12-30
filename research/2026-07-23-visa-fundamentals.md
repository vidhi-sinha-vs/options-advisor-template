# Visa (V) fundamentals pass — core-LEAP entry decision

**Run:** lite tier, 3-vote adversarial, **2026-07-23**.
**Question:** Visa (V) fundamentals pass for a core-LEAP entry decision (18-36mo horizon) and watch-universe addition, July 2026. Context: V trades ~$350.8 (IV 26 vs RV 22, uptrend), TTM net margin 51.7% (verified via Polygon financials), reports fiscal Q3 on July 28 2026 AMC (confirmed), and consensus shows FY2026 EPS $13.10 (+14.2%) / FY2027 $14.83 (+13.2%) implying fwd P/E ~26.8 and PEG ~1.8-1.9 — above the user's ~1.4 marginal-pass line, so the conviction override ('pay up for exceptional fundamentals') is the live question. Decide three legs on primary sources (10-Q/8-K/earnings call, Visa IR, court/regulatory filings) wherever possible: (1) GROWTH/FRANCHISE DURABILITY — payments volume, cross-border volume, processed transactions, value-added-services growth rates and trajectory over the last 2-4 quarters; is low-teens EPS growth decelerating or stable; buyback pace and its EPS contribution. (2) DISRUPTION & REGULATORY REALITY-CHECK — the thesis-critical leg on a 2028 horizon: (a) stablecoins: is there verified evidence of payment-volume displacement vs Visa's own stablecoin rails adoption ($4.5B annualized settlement run-rate reported Jan-2026, Visa Direct stablecoin pre-funding pilot Apr-2026 — verify these), (b) Credit Card Competition Act status and realistic passage odds, (c) DOJ antitrust suit scope and worst-case, (d) UK Competition Appeal Tribunal interchange ruling exposure; which of these is priced/material vs headline noise. (3) VALUE — verify fwd P/E, PEG on credible consensus, FCF yield, vs V's own 5-10yr multiple history; state whether the PEG/fwd-P/E screen passes, fails, or lands marginal. Name what remains unverified. The user's gate is fundamentals-FIRST (value screen + conviction primary; cheap vol never rescues weak conviction; asymmetric override allows paying up for exceptional fundamentals).

> **Why this file exists.** This run completed on 2026-07-23 and existed ONLY in
> the gitignored `research/.runs/`. It had no tracked report, no `memory/INDEX.md`
> line, and no `RESEARCH.md` mention — the exact single-copy failure the
> 2026-07-24 audit recorded as F5 and marked APPLIED, recurring one day *earlier*
> from a directory F5's backfill never looked at (audit 2026-07-29, F-A6).
> Exported verbatim from the run artifact; nothing here was re-derived.

**Verification caveat (audit F-A15):** the harness runs three
identically-prompted verifiers on one model tier, each grounded by its own
independent `WebSearch`. That is real error-detection — 35% of tallies split —
but it is NOT the "distinct lenses" that `RESEARCH.md` used to claim, and there
is no human-label calibration, so treat `conf` as a heuristic grade and never as
a measured probability.

**Refresh-by: 2026-10-23** (quarter-snapshot fundamentals; the next print
supersedes it — see `research/README.md`).

---

### Confirmed (10)

- **Visa's Q2 FY2026 (quarter ended March 31, 2026) core volume growth was strong and accelerated slightly quarter-over-quarter: payments volume +9% YoY (constant dollar), total cross-border volume +12%, processed transactions +9%; total payments volume growth (constant dollar) rose from 8% in Q1 FY2026 to 9% in Q2 FY2026.**
  - vote 3-0 · conf high

- **EPS growth in Q2 2026 outpaced net income growth due to buybacks: GAAP net income grew 32% YoY to $6.0B while GAAP EPS grew 36% to $3.14; Visa repurchased $7.894B of stock in the quarter alone ($11.659B YTD) and its board authorized a new $20.0B multi-year buyback program.**
  - vote 3-0 · conf high

- **Visa's own FY2026 guidance implies EPS growth is expected to decelerate from the ~20% non-GAAP pace reported in Q2 2026 to just mid-to-high-single-digit in Q3 2026 and low-teens for the full fiscal year (non-GAAP adjusted constant-dollar basis) — i.e., management itself is guiding down from the H1 run-rate, not flagging acceleration.**
  - vote 3-0 · conf high

- **Visa's total cross-border volume grew 12% YoY (constant dollars) in fiscal Q2 2026 (quarter ended March 31, 2026), with cross-border volume ex-intra-Europe up 11%.**
  - vote 3-0 · conf high

- **Total processed transactions were 66.1 billion for the three months ended March 31, 2026, a 9% increase YoY; payments volume also grew 9% YoY in constant dollars.**
  - vote 3-0 · conf high

- **Visa's stablecoin settlement pilot program reached a $7 billion annualized run rate as of the April 29, 2026 announcement, up 50% quarter-over-quarter — a materially higher and faster-growing figure than the $4.5B run-rate reported in January 2026, indicating Visa's own stablecoin-rail adoption is accelerating rather than being displaced.**
  - vote 2-1 · conf high

- **Visa's fiscal Q2 2026 (quarter ended March 31, 2026) net revenue grew 17% YoY to $11.23 billion and net income rose to $6.02 billion from $4.58 billion (~31% YoY growth), indicating profit growth outpacing revenue growth rather than decelerating into the July 28 2026 Q3 print.**
  - vote 3-0 · conf high

- **Processed transactions grew 9% YoY to 66.1 billion in fiscal Q2 2026, a directly checkable proxy for core payments-volume/transaction growth trajectory feeding the franchise-durability leg.**
  - vote 3-0 · conf high

- **Visa's payments volume grew 9% in constant dollars for the fiscal quarter ended March 31, 2026 (fiscal Q2 2026, reported April 28, 2026).**
  - vote 3-0 · conf high

- **Total cross-border volume grew 12% YoY in fiscal Q2 2026 (cross-border ex-intra-Europe grew 11%), indicating the higher-margin cross-border segment is outpacing overall payments volume growth.**
  - vote 3-0 · conf high

### Killed in verification — do not cite (2)

- **Visa's non-GAAP EPS grew 20% YoY to $3.31 in fiscal Q2 2026 (GAAP EPS grew 36% to $3.14), a figure notably above the low-teens EPS growth rate implied by FY2026/FY2027 consensus cited in the research question, suggesting no near-term deceleration as of this quarter.**
  - vote 1-2

- **Visa now supports nine blockchains total for its global stablecoin settlement pilot program, having just added five (Arc, Base, Canton, Polygon, Tempo) to its four existing ones (Avalanche, Ethereum, Solana, Stellar) — evidence Visa is building multi-chain settlement infrastructure itself rather than ceding ground to stablecoin rails.**
  - vote 1-2


---

## Gate status

This pass was never carried into a decision. **No entry was approved, and
own-worthy was not declared.** Anything below the value/quality legs needs
re-running against a current print before it can gate a LEAP entry.
