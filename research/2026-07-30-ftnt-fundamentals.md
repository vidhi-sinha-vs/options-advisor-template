# FTNT fundamentals — cash-secured put with ASSIGNMENT INTENT

**Run:** `wf_44ff9e40-404` (lite tier, 56 agents, 0 errors)
**Date:** 2026-07-30 · **Refresh-by:** 2026-11-05 (next print, est.)
**Decision it serves:** whether Fortinet is a company the user would be content to OWN if a
CSP is assigned — not merely a premium sale. The working premise going in was a
net margin above 20%.

**Stats:** 13 sources · 64 claims extracted · 12 verified (3-vote adversarial) ·
**10 confirmed / 2 killed / 0 unadjudicated** · 7 findings after synthesis.

---

## VERDICT: 3 legs PASS, **VALUE LEG FAILS** (closed post-run, §4b), competitive position UNEXAMINED.

| Leg | Verdict |
|---|---|
| **Profitability / margins** | **PASS** (high confidence) |
| **Growth durability** | **PASS** — and it refutes the question's premise |
| **Balance sheet** | **PASS** |
| **Value** | **FAIL** — closed deterministically post-run, see §4b (PEG 2.86–3.03) |
| Competitive position (PANW/CRWD/ZS/Cisco) | **NOT ADJUDICATED** |

---

## 1. Profitability — PASS. The 20% net-margin premise was right, and low.

Q2 2026 (reported 2026-07-29), all GAAP:
- **Net margin 29.6%** — net income **$606.3M** on revenue **$2,047.9M**
- **Operating margin 33.7%** (headlined 34%), **+560bps YoY**
- Diluted EPS **$0.82, +44% YoY**

*(3-0, merged from three unanimous claims, all against the primary earnings release.)*
Net margin is a two-line derivation — the release does not print it directly. EPS
cross-validates net income (~740M diluted shares x $0.82 ≈ $606M), confirming GAAP not
non-GAAP. **One adjacent claim was REFUTED 1-2:** that the 34% was "well above typical
peer averages." The number stands; the peer comparison does not.

## 2. Growth durability — PASS, and the firewall-refresh-is-ending thesis is backwards

| | Q1 2026 | Q2 2026 |
|---|---|---|
| Product revenue | $645M, **+41%** | **$773M, +52%** |
| Billings | $2.09B, **+31%** | **$2.37B, +33%** |

Both **accelerating sequentially**, and product growth outpaces the 26% total revenue
growth. Not an easy-comp artifact: Q2 2025 product revenue grew a modest 13%, so the base
was not depressed. CFO Christiane Ohlgart attributed it to unit growth **plus ASP increases**
as customers move to higher-performing boxes, explicitly rebutting a pull-forward reading,
and tied it to AI traffic, sovereign SASE and regulatory tailwinds. *(3-0 on figures;
2-1 on the "accelerating not ending" interpretation.)*

Analysts pressed management on sustainability on the call — a fair open question, not a
contradiction.

## 3. Balance sheet — PASS

As of 2026-06-30: cash **$2,934.9M** (cash + investments **$4,468.7M**) against
**$496.9M** of long-term debt and no current portion — roughly **9x coverage**. H1 2026:
**$972.8M** of buybacks and **$500.0M** of senior notes repaid at maturity (the 1.0%
notes due 2026-03-15, a distinct tranche — no double-counting). *(2-1; the dissent is on
the "deleveraging" gloss, not the figures.)*

**GAP:** buyback dollars are verified, **net share count is not** — $972.8M of repurchase
says nothing about whether SBC issuance offsets it. Customer and geographic concentration
produced **zero** claims.

## 4. Value — CANNOT BE SCORED

**No forward P/E, no PEG, no FCF yield survived verification.** FTNT cannot be placed on
the COHR 0.86 PASS / MRVL 1.38 MARGINAL / ISRG 1.6-2.6 FAIL ladder, and the ~54x trailing
multiple is neither justified nor refuted here.

**This is the THIRD consecutive recurrence of the same failure mode** — the COHR file
records "the gate's value screen ... produced no surviving claims"; the MRVL file records
"the valuation half ... produced zero claims that survived verification." Both were closed
deterministically post-run. That step is now owed for FTNT.

**Bounding arithmetic exists but is UNVERIFIED and must not be treated as a screen result:**
PEG lands ~1.23 on Q2 EPS growth of +44%, or ~2.8 on the 19% guided revenue growth. **The
whole value leg hinges on which growth rate is the right denominator** — one side of the
MRVL marginal line, one side well past ISRG's fail.

---

## 4b. VALUE LEG — CLOSED DETERMINISTICALLY POST-RUN: **FAIL**

*Added 2026-07-30 after the run, the same way COHR's and MRVL's value halves were closed.
Source: stockanalysis.com, **44 analysts, updated 2026-07-30**, price $154.51 (Polygon close).*

**Inputs (dated and attributed, not model-recalled):** trailing P/E **54.14** · site forward
P/E **43.94** · site PEG **2.86** · FY2026 consensus EPS **$3.16** (41 analysts; range
$3.11–$3.37) · FY2026 EPS growth **14.48%** (range 12.7%–22.1%) · FY2026 revenue $7.81B
(+14.91%). **FY2027/FY2028 estimates are paywalled**, so this closes on ONE forward year.

| Method | Fwd P/E | Growth | PEG |
|---|---|---|---|
| A — site forward P/E ÷ consensus EPS growth | 43.9 | 14.5% | **3.03** |
| B — price ÷ FY26 consensus EPS, ÷ same growth | 48.9 | 14.5% | **3.38** |
| C — most generous: high EPS ÷ high growth | 45.8 | 22.1% | **2.07** |
| D — bull case using the Q2 EPS growth of +44% | 43.9 | 44.0% | 1.00 |
| — site's own published PEG | | | **2.86** |

**The run flagged that the bounding arithmetic straddled the line (~1.23 vs ~2.8). It does
not, once real consensus is used.** Method D is the only one that clears, and its
denominator is a SINGLE QUARTER's EPS growth. The 44 analysts covering the name forecast
**14.5% for the full year** — that is the defensible PEG denominator, and every
consensus-based method lands **2.07–3.38**.

**Against the ladder:** COHR 0.86 PASS · MRVL 1.38 MARGINAL · ISRG 1.6–2.6 FAIL ·
**FTNT 2.86–3.03 → FAIL, worse than the name that already failed.** Even the most generous
consensus construction (2.07) sits above ISRG's fail band.

**Assignment does not rescue it.** At a Sep-18 140P's effective entry of **$134.45**:
forward P/E **42.5x**, PEG **2.94**. A 13% discount to a full price is still a full price.

**Street posture corroborates:** 44 analysts — 10 Strong Buy, 1 Buy, **29 HOLD**, 1 Sell,
3 Strong Sell. Average target **$152.41, i.e. 1.4% BELOW spot**; median $160, +3.6%. J.P.
Morgan carries a **Sell at $118** (raised from $100) dated 2026-07-30. The street does not
think this is cheap either.

**Two research gaps closed by this pass:**
- **Net dilution:** shares outstanding **−3.40% YoY**, −0.39% QoQ. The $972.8M of buybacks
  is real net shrinkage, not SBC offset.
- **ROIC vs WACC:** **58.61% vs 10.21%** — a ~48-point spread. Exceptional capital
  efficiency, and it is the strongest single number in this file.
- FCF yield **2.78%** (P/FCF 35.98), against MRVL's 0.9%.

**What this changes:** nothing about the quality legs, which stand. FTNT is a
high-quality, highly capital-efficient business that is **expensively priced**, and the
value screen — the primary gate in QF-001 — **fails**. For a CSP the operative gate remains
FW-1.6 assignment-acceptable, and this is the number that decision must be made against.

## 5. The live bear vector: guided deceleration

FY2026 revenue guided to **$8.020–8.180B ≈ 19% YoY growth**, against a **26% Q2 actual**
and 33% billings growth. The raise followed beating the high end of Q2 guidance on both
revenue and profitability — which argues conservatism. But **two consecutive quarters of
accelerating product revenue against a full-year guide implying deceleration** is the
specific tension, and against a ~54x trailing multiple it is the de-rating risk.

## 6. What is NOT established

- **FCF margin and its trend.** A Q2 FCF figure of $965.6M (~47% of revenue) appears only
  inside verifier reasoning, never as an adjudicated claim. No 4-6 quarter trend for any
  metric except the two-quarter product/billings series above.
- **Competitive position.** Nothing on Palo Alto, CrowdStrike, Zscaler or Cisco survived.
- **SASE / SecOps segment detail.** No segment revenue, growth rate or ARR verified — SASE
  appears only as qualitative management commentary. For an assignment-intent hold, whether
  growth is core-firewall refresh or genuine platform expansion matters a great deal.
- **Net dilution** after buybacks.

## 7. Open questions

1. Forward P/E on attributable FY2027 EPS, and does PEG land under 1.38 or above it? The
   bounding arithmetic straddles the line.
2. Is the 26%-actual vs 19%-guided gap conservatism or real H2 moderation?
3. How much of the 33% billings growth is SASE/SecOps vs core firewall refresh?
4. Competitive read vs PANW / CRWD / ZS / Cisco — share shift, pricing, SASE displacement.
5. FCF margin trend and net share count after buybacks less SBC.

## 8. Sources

- FTNT Q2 2026 earnings release (primary): https://www.globenewswire.com/news-release/2026/07/29/3335555/0/en/Fortinet-Reports-Strong-Second-Quarter-2026-Financial-Results.html
- FTNT Q1 2026 release: https://www.globenewswire.com/news-release/2026/05/06/3289336
- In-repo precedents: research/2026-07-14-cohr-fundamentals.md, research/2026-07-14-mrvl-fundamentals.md, research/2026-07-21-isrg-fundamentals.md

**Scope:** research synthesis applying the repo's QF-001 screen to public filings. Not
personalized investment advice, not a recommendation. The CSP still runs the full FW-§1
gate path; for a CSP the operative test is FW-1.6 assignment-acceptable (CL-14).
