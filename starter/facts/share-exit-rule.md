---
name: share-exit-rule
description: Shares are held on a 3-5 year horizon and exited early only on a fundamental reason. A written price line is a prompt to re-read the fundamentals and a no-averaging-down line, never a sell order.
type: rule
kind: rule-default
---

**Rule:**
- Horizon: 3-5 years (`share-horizon-3-5y`).
- Early exit ONLY on a fundamental reason: a pre-written tripwire in the name's fundamentals fact is hit (growth deceleration below the stated line, a margin break, a free-cash-flow sign change, loss of a top customer, a cycle turn for cyclicals), or a thesis-breaking fact about the issuer.
- A fired written invalidation level means: re-read the fundamentals against the tripwires, and no averaging down. It ends in a recorded ruling — hold-with-reason or exit — never in "pending". At a fire the question is "was a pre-written tripwire hit?".
- Guardrails carried with the rule:
  1. Tripwires are written BEFORE the drawdown, per name. A fundamentals fact without a TRIPWIRES section is incomplete for this rule.
  2. Fundamentals lag price, so sizing (per-name realized volatility), the cluster caps and building the lot over time carry the drawdown risk.
  3. The rule protects CLOSED theses only. A lot bought while a fundamentals gate is still open is provisional.
  4. Refresh discipline: a fundamentals fact past its refresh-by date reads as unknown.

**Why:** On a multi-year horizon a price line alone is not a reason to sell; the evidence does not show stop-losses beating holding (RESEARCH.md §4h). Tying the exit to tripwires written in advance keeps the decision about the business rather than the tape.

**Yours to set:** SET YOUR OWN per-name tripwires in each fundamentals fact. Confirm or change the 3-5 year horizon.
