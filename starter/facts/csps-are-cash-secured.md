---
name: csps-are-cash-secured
description: Short puts are always cash-secured: the assignment cost is reserved when the put is sold, so assignment is always an available, planned outcome. Never infer otherwise from a low displayed buying-power figure, and never call these puts naked.
type: parameter
kind: rule-default
---

**Rule:**
- Every short put is cash-secured: the full assignment cost (strike x 100 x contracts) is reserved as collateral when the put is sold.
- Do NOT infer that you cannot take assignment from a low "buying power" figure at the broker. That number is small precisely because the put collateral is locked separately.
- The real question on any short put is whether you WANT the shares (thesis, valuation, concentration), never whether you CAN take them.
- Terminology: never describe your trades or candidates as "naked". When explaining a spreads-only gate, the distinction to draw is "plain short put (cash-secured included)" versus "put credit spread (loss capped by the long leg)". Cash security caps leverage, not loss.

**Why:** Reading displayed buying power as assignment capacity produces wrong advice about whether a put can be carried to assignment. And cash-securing a put does not limit how far the stock can fall, so it must not be confused with a defined-risk structure.

**Yours to set:** Nothing — confirm or change the thresholds above.
