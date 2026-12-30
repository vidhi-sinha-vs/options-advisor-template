---
name: value-ladder-params
description: Pinned PEG ladders for the fundamentals gate. Long-dated calls: fail above 1.6, marginal line about 1.38. Share lots: fail above 2.0, 1.6-2.0 marginal with a conviction note. PEG is forward P/E on next-fiscal-year consensus EPS over consensus forward EPS growth.
type: parameter
kind: rule-default
---

**Rule:**
- Construction (pinned): PEG = forward P/E on next-fiscal-year consensus EPS, divided by consensus forward EPS growth. Use the same adjusted basis every time.
- LEAP-entry ladder: `fail_line: 1.6` (FAIL above 1.6); `marginal_line: 1.38` (MARGINAL at about 1.38 and up to the fail line).
- SHARE-lot ladder: `share_fail_line: 2.0` (FAIL above 2.0); 1.6-2.0 = MARGINAL, and your one-line conviction note is required at the tranche.
- Straddle rule: when different constructions land on opposite sides of a line, report all of them. On the LEAP ladder that is report-only. On the SHARE ladder, a straddle between the pinned next-fiscal-year construction and the FY+2-forward construction reads MARGINAL, never PASS.
- Override: your written one-sentence conviction note can carry a name above either fail line, case by case; there is no ceiling on the override.
- Rejected: a separate, looser tier for "quality" names. Parked: a rule based on a peer or history median.

**Why:** No study validates any PEG cut-off (RESEARCH.md §4n); the lines are a consistency device against drift, an owner parameter and never empirically derived. The share line is looser because of tenor: a share holder can wait out a de-rating and an option cannot (§4n finding 3).

**Yours to set:** SET YOUR OWN fail and marginal lines if your valuation tolerance differs, and your own conviction notes.

**Unclear in source:** the LEAP marginal level is given as a single line (about 1.38), not as an explicit band; reading "1.38 up to 1.6 = MARGINAL" is an inference.
