---
name: csp-cap-structure
description: Cash-secured-put caps are collateral-primary: total short-put collateral at most 40% of the live options-account value, at most 20% per name, and a two-tier name count (full-size names plus a capped small sleeve). Puts in every account count as one book.
type: parameter
kind: rule-default
---

**Rule:**
1. PRIMARY cap: total short-put collateral across all open cash-secured puts <= 40% of the live value of your options account, re-derived at each portfolio refresh.
2. Per-name cap: <= 20% of that same account value.
3. Name count is two-tier: at most 3 FULL-SIZE names, PLUS a SMALL SLEEVE of small positions that do not consume a full-size slot. The small sleeve has a per-position collateral line and a total line. Several contracts in one small name count as ONE small-sleeve position, so small names cannot multiply into unbounded monitoring load.
4. The slot, per-name and total caps count short puts in EVERY account as one book; the denominator stays the live value of the options account.
5. Where an account's cash also funds a share campaign, the campaign comes first: a put may use only what the campaigns do not need, and that need is stated before any put in that account is sized.
6. Cash is the physical ceiling — the puts are cash-secured, so no cap ever exceeds free cash.

**Why:** A bare name-count cap prices a small slot the same as a large one, which mismeasures both risk and attention. A collateral cap is what keeps the slots from becoming an all-assign-together stock portfolio in a selloff; the small-sleeve total guards against tail-count creep.

**Yours to set:** The dollar lines — the collateral above which a name is full-size, the per-position ceiling for the small sleeve, and the small-sleeve total — are sized from your own account value by `starter/derive_caps.py` and recorded in the `risk-caps` fact; confirm or change them. SET YOUR OWN options account (the denominator) and which accounts' cash is reserved for share campaigns first.

**Unclear in source:** how to classify a position whose collateral falls between the small-sleeve per-position line and the full-size line; the source settles that case by case rather than by rule.
