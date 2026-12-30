---
name: leap-fundamentals-first
description: Long-dated call entries are fundamentals-first: the value screen plus your stated conviction in the business is the primary gate, and a cheap IV percentile is a tiebreaker only. Cheap volatility never rescues a company you are not sure of.
type: parameter
kind: rule-default
---

**Rule:**
- Every LEAP entry must pass BOTH filters, with fundamentals primary: the value screen (cheap forward P/E and PEG, quality fundamentals) AND your stated conviction in the business — passing on the numbers alone is not enough.
- IV-percentile cheapness is a tiebreaker only.
- The asymmetry is explicit: slightly expensive options on a fundamentally excellent company are acceptable (paying up for quality is allowed); cheap options on a weak or unconvincing company are never acceptable.
- The screener's `leap_lens` is a FINDING tool only. A lens result is not a candidate until fundamentals pass.

**Why:** A LEAP is a multi-year bet on the business, so a low IV reading cannot make up for a thesis you do not hold; the vol screen passes names that fail on conviction. This is encoded as the first entry criterion of the Core LEAP Sleeve in RISK-LEVELS.md.

**Yours to set:** Your conviction is the input here — the advisor asks for it and never assumes it. Nothing else — confirm or change the thresholds above.
