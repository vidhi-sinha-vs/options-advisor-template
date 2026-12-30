---
name: overwrite-add-on-guard
description: Any proposal to add contracts to an open overwrite / PMCC ticket first states that ticket's mark-to-credit ratio against its 1.5x loss line; a fired line means no add-on and the FW-8.3 decision leads the readout instead.
type: parameter
kind: rule-default
---

**Rule:**
1. Before any add-on proposal (more contracts on an open name + expiry ticket), the readout states the ticket's current mark-to-credit ratio, per tranche, against the 1.5x loss line (`book-risk-params` loss_trigger_multiple) - from the stored marks, and on your live mark when you have given one. Delayed quotes are labelled as delayed.
2. A FIRED line (ratio >= 1.5x on any tranche) = NO add-on. The readout leads with the FW-8.3 decision for that ticket - close / one credit-only roll per FW-8.1 / accept - and only after you rule on it may new capacity on the name be gated, as a fresh ticket if the old one closed.
3. Unfired: the ratio is still stated on the proposal line, beside the IVP coverage binding (`ivp-coverage-binding`) and the pacing count.

This is a readout duty; it changes no gate and no threshold.

**Why:** Without this check an add-on can be ranked as the easy choice ("no new ticket needed") while the legs already open are past their loss line - stacking more short calls onto a position that should be getting a close-or-roll decision.

**Yours to set:** Nothing - confirm or change the thresholds above.
