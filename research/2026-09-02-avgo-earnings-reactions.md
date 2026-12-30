# AVGO earnings-reaction history — prep for the 2026-09-02 AMC print

**Type:** market observation (descriptive statistics, n=9 — NO edge claim, no timing rule).
**Sources:** Market Chameleon AVGO Earnings-Dates page (read 2026-09-02: implied straddles, three recent
price effects, tonight's 8.1% implied) + Polygon daily bars 2024-01→2026-09 (reactions/drifts computed;
print dates cross-checked against MC where shown, cadence otherwise).
**Refresh-by: 2026-09-04** — superseded the moment tonight's print lands; fold the new row in then.

## The last nine prints (all AMC; reaction = next-session close-to-close)

| Print | Reaction | 20d run INTO print | +1wk drift | +1mo drift | Implied straddle |
|---|---|---|---|---|---|
| 2024-06-12 | +12.3% | +8.4% | −1.2% | +0.9% | — |
| 2024-09-05 | −10.4% | +12.1% | +22.4% | +27.8% | — |
| 2024-12-12 | +24.4% | +4.1% | −1.8% | +2.1% | — |
| 2025-03-06 | +8.6% | −22.7% | +0.3% | −20.9% | — |
| 2025-06-05 | −5.0% | +26.9% | +0.7% | +12.5% | — |
| 2025-09-04 | +9.4% | +1.5% | +7.5% | +0.2% | — |
| 2025-12-11 | −11.4% | +14.4% | −5.4% | −5.6% | 6.6% |
| 2026-03-04 | +4.8% | −0.9% | +1.0% | −5.5% | 7.6% |
| 2026-06-03 | −12.6% | +12.1% | −8.0% | −11.5% | 8.8% |

Tonight (2026-09-02): implied straddle **8.1%**; 20d run into print **−11.7%** (crash-flagged in the scan).

## What the sample shows (descriptive, n=9)

1. **Prints are big.** Mean |reaction| ≈ 11.0%, median ≈ 10.4%. Tonight's 8.1% implied is BELOW the
   realized average; in the three prints where MC shows the implied, the actual exceeded it twice
   (12/2025 1.7x, 6/2026 1.4x) and undershot once (3/2026 0.6x).
2. **Run-up in, reaction out — inverse.** Every double-digit DOWN reaction followed a strong 20d run-up
   into the print (+12.1→−10.4, +14.4→−11.4, +12.1→−12.6; also +26.9→−5.0). The UP reactions came off
   flat or sold-off run-ins (−22.7→+8.6 is the cleanest analog to tonight's −11.7% setup). Pearson r on
   the 9 pairs ≈ −0.65 — small sample, stated as description only.
3. **Regime change in the down-print aftermath.** 2024-09's −10.4% bounced +22.4% in a week; the two
   RECENT down prints kept falling (12/2025: −5.4% wk / −5.6% mo; 6/2026: −8.0% wk / −11.5% mo, −11.8%
   over 91 days per MC). A post-print dip has NOT recently been an automatic put-selling opportunity —
   the Workflow-2 re-gate (fresh crash-speed, downtrend filter, traded-expiry VRP) is what stands
   between the deploy plan and that pattern; do not soften it because the window was pre-named.

## Decision relevance for the 9/3 post-print window (advice frame only)

- If tonight is a DOWN print: expect the crash flag to deepen; recent precedent says no hurry — the
  re-gate on merits governs, and waiting days has recently been free or better.
- If tonight is an UP print: IV crush + a cleared run-up; the CSP case then rests on the re-gated
  numbers, not this table.
- Nothing here feeds a gate, size, or rank. Any deployment still routes through
  the full Workflow-2 path.
