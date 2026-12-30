---
name: leap-lens-dual-screening
description: Screen both directions every time: high IV percentile gives premium-selling candidates, low IV percentile on value-screen passers gives long-dated-call candidates (FW-7.7). The lens finds and never qualifies; the fundamentals-first gate decides entry.
type: parameter
kind: rule-default
---

**Rule:**
- Every screening pass outputs TWO lists:
  1. a premium-sell list — names at or above the IV-percentile floors;
  2. a LEAP-watch list — names that pass the value screen (cheap forward P/E and PEG, quality) with IV percentile below about 40 and a technical base or support.
- When a name "fails" the premium gate on low IV, say that this may be the LEAP signal rather than dropping the name.
- LEAP entry profile the watch list is looking for: 18-36 month expiry, about 0.75-0.85 delta, entry at support, low IV percentile.
- The lens finds; it never qualifies. Fundamentals plus your conviction are the primary entry gate (`leap-fundamentals-first`), and IV percentile is a tiebreaker.

**Why:** Selection is two-sided — a high-IV regime favours selling premium, a low-IV regime favours buying long-dated calls. A screener that ranks only by IV richness buries the LEAP candidates at the bottom by construction (FW-7.7).

**Yours to set:** Nothing — confirm or change the thresholds above. Sizing for what the list finds lives in `core-leap-sleeve`.
