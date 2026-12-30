---
name: unscored-gate-correction
description: A fundamentals run whose value leg is unscored has no verdict: never summarize it as a pass tally, because the value screen is the deciding gate and the research harness reliably cannot score valuation without a manual close.
type: feedback
kind: method-note
---

**Finding:** A fundamentals run that passes the quality legs but leaves the value leg unscored has produced no verdict. The value screen is the deciding gate, and an unscored gate is not a neutral one. Reporting "three of four legs pass" reads as nearly actionable when the deciding leg is simply blank. The deep-research harness has repeatedly failed to score valuation — value-side claims do not survive verification — so the deterministic post-run close is what actually decides a name.

Related trap: the income screen and the ownership gate can disagree. A name can rank high on income (rich VRP, uptrend, no near event) and still fail the test that matters for a cash-secured put, FW-1.6 assignment-acceptable — a good business at a full price.

**How to apply:** When the value leg is unscored, do not report leg counts. Say "the deciding gate has not been evaluated — no verdict exists yet", and do the deterministic value close before presenting anything. Treat every fundamentals run as incomplete until that close is done. If a verdict later changes, state what actually changed (a leg went from unscored to scored), not time or price. Log a usage event for every work-up, so friction like this is visible to the improvement loop.
