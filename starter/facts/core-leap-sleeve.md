---
name: core-leap-sleeve
description: Conviction long-dated calls run as their own sleeve beside the weekly risk levels: one name at most 25% and the whole sleeve at most 60% of the live options-account value. Entry is 18-36 months, about 0.75-0.85 delta, fundamentals-first, with a 12% vol-only extrinsic gate.
type: parameter
kind: rule-default
---

**Rule:** Conviction LEAPs are a separate track with their own budget, not a rung on the weekly ladder. Short-dated long options stay under Level 4, and the ladder's short-premium caps are unchanged by this sleeve.
- Sizing (percentage-based, recalculated at entry): one LEAP name <= 25% of the base; all LEAPs together <= 60% of the base.
- Base (denominator) = the live value of your options account, re-marked at every portfolio refresh. Numerator = every held core LEAP in ANY account; the 25% cap is read per name across accounts. A net-worth base is rejected — it would let LEAPs consume the whole options account.
- Going over either cap needs a written exceptional-conviction note AND a second look (a second person or a cooling-off day). A cap crossed by drift (marks up, or base down) forces nothing; it blocks adding. Never read a pass produced by a deposit or a drawdown as new headroom.
- Entry, all required, fundamentals first (`leap-fundamentals-first`): 18-36 month expiry; about 0.75-0.85 delta; liquid chain; price at or near defined support; a written invalidation level BEFORE entry; staged entry (halves) preferred over all-in.
- Hard vol gate for these deep-ITM (0.75+ delta) buys: the target contract's VOL-ONLY extrinsic <= 12% of premium, where vol_extrinsic = premium - intrinsic - K(1 - e^(-rT)). Exactly 12.0% passes. State both decompositions in $ and % at entry. Every other option purchase keeps the never-buy-at-panic-IV block.
- Conditional delta extension: only when NO strike in 0.75-0.85 passes the vol gate, the strike search may extend to 0.90 delta. The lowest vol-extrinsic passer wins, the pick is labelled extended-band, and the leverage caveat is stated (deeper delta trades leverage for lower extrinsic).
- IV percentile below about 40-45 is a soft preference and tiebreaker only.
- Harvest conversation (FW-5.7) fires at delta 0.92, kept above the 0.90 search ceiling on purpose.

**Why:** A conviction LEAP does not fit a per-trade weekly cap, and without its own cap the sleeve would crowd out the income engine's collateral. Every entry criterion is practitioner convention, none is evidence-backed at LEAP tenor (RESEARCH.md §4j); the 12% line is an internal calibration that strips out rate carry (§4o).

**Yours to set:** SET YOUR OWN options account as the base, and who gives the second look. Confirm or change the 25% / 60% caps, the 0.90 extension ceiling and the 0.92 harvest line.

**Unclear in source:** (1) RISK-LEVELS.md measures the 60% total "at cost" while the fact's own cap checks use current marks. (2) Whether a LEAP bought as the long leg of a covered-call package is exempt from the vol gate was never decided.
