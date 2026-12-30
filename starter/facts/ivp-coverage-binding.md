---
name: ivp-coverage-binding
description: When a name's IV percentile reads under its floor (50 general / 66 semis), the overwrite / PMCC ticket's coverage is bound at its first tranche - no add-on contracts until a fresh read clears the floor or the ticket closes.
type: parameter
kind: rule-default
---

**Rule:**
- Trigger: the mandatory pre-trade IV-percentile read for the name is UNDER its floor (50 general / 66 semiconductors - themselves low-confidence sizing lines).
- Binding: the ticket's coverage (contracts written against the lots executable on that name in that account) is capped at the level of the ticket's FIRST tranche. No add-on inside the ticket while the reading stays under the floor.
- The cap lifts when (a) a fresh read is above the floor, or (b) the ticket closes - a new ticket re-reads IVP and starts a new first tranche.
- Unchanged: the strike / delta lever (shield end under the floor), FW-1.5 posture and the FW-2.1 coverage bands, which still bound the first tranche itself (25-50% in a strong uptrend), the rent floor, pacing caps, resting exit, the 1.5x loss line, both rows per `overwrite-band-pricing-rule`.
- Readout: every overwrite / PMCC proposal states "IVP <n> vs floor <f> -> coverage bound at first tranche (<k> of <N> lots)" or "IVP above floor -> coverage open to the regime band". An add-on proposal on a bound ticket defaults to no-write and says why; your one-word override stays yours.

**Why:** A ticket built up by add-ons while implied volatility is cheap collects thin premium on a growing short position, so a sharp move up runs over the whole stack. With this rule the IVP dial pulls both levers - strike and size. House convention, not evidence.

**Yours to set:** Nothing - confirm or change the thresholds above. (The per-sector IVP floors live in `iv-percentile-floor`; SET YOUR OWN there if your names differ.)
