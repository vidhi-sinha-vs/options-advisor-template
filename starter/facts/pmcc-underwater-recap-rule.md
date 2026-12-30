---
name: pmcc-underwater-recap-rule
description: Over an underwater long LEAP, a short call is allowed only at a strike where the whole package (LEAP sold at bid + credit - overrun) closes at or above zero in every assignment branch, or with your explicit one-word acceptance at that proposal.
type: parameter
kind: rule-default
---

**Rule:**
1. Effective basis = LEAP cost minus the net realized P&L of every short call already written and closed over it (net of buybacks, not the gross credits).
2. A LEAP is UNDERWATER when its live mark is below the effective basis.
3. Over an underwater LEAP a short call is allowed only at a strike where the PACKAGE closes >= 0 in EVERY assignment branch: LEAP sold at bid (model price at the branch spot, under two IV scenarios - current and a lower one - less a stated bid haircut) + credit received - overrun above the strike. Evaluate at the strike, at a +10% and a +20% rip, and at the far-rip asymptote. State the binding (worst) branch with its number at every proposal, labelled an estimate.
4. The only exception below that test is your explicit one-word acceptance of the cap at that proposal - never carried forward from an earlier yes.
5. Every re-cap proposal on any PMCC leg states: the package breakeven (LEAP strike + effective basis, kept as a reference line - it is no longer the test), where the strike sits relative to it, and the instruction that on assignment you SELL the LEAP, never exercise it.
6. Over a LEAP that is NOT underwater, the ordinary FW-1.5 posture and the rent floor govern; this rule adds nothing.

**Why:** The short call does not create the loss - that is the LEAP's existing drawdown - but a cap set too low removes the path out of it: on a sharp recovery the capped package is locked below zero while the uncapped LEAP would have recovered. Exercising the LEAP to deliver is always the worst path because it throws away the remaining extrinsic. House convention about risk shape, not evidence. Accepted cost: the admitted strike moves with the model and with IV, so it is not a bright line, and qualifying strikes are often far out of the money and pay under the rent floor - in practice the rule often means staying uncovered.

**Yours to set:** The bid haircut and the lower-IV scenario used in the test - SET YOUR OWN. Whether "at or above zero" is your objective or you would accept a small locked loss for the rent - SET YOUR OWN.
