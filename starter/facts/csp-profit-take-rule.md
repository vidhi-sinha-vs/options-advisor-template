---
name: csp-profit-take-rule
description: Every cash-secured put gets a resting good-till-canceled buy-to-close at 50% of the credit, placed at entry; the 1.5x loss line stays the cut point. Owner convention, not evidence-backed.
type: parameter
kind: rule-default
---

**Rule:**
- Every cash-secured put gets a resting GTC buy-to-close placed AT ENTRY at 50% of the credit received (round to the tick).
- The cut point is unchanged: the 1.5x loss line (`book-risk-params` `loss_trigger_multiple`) and the written review it triggers.
- There is no separate high-volatility bucket for puts: the call rule's 40% / 50% split (`overwrite-profit-take-rule`) does NOT carry over to puts.
- Every put proposal states strike, expiry, credit, the resting buy-to-close price (0.50 x credit) and the loss line. That settles the "exit written before entry" check.

**Why:** Exit rules are written before entry (RISK-LEVELS.md, execution rule 2), and a resting order takes the profit without anyone watching the screen. This is an owner convention and is labelled as one; it is never presented as evidence-backed.

**Yours to set:** Nothing — confirm or change the thresholds above.
