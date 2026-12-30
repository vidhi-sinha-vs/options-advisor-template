---
name: overwrite-roll-budget
description: Max one roll per short-call / overwrite position (two only as a named exception), never a chain of defensive rolls paid for in debits; once the budget is spent, close it or accept the outcome.
type: parameter
kind: rule-default
---

**Rule:**
- Every overwrite / short-call recommendation carries a roll budget of **1**. A second roll is allowed only as your explicit exception, named at the time. Never a chain of defensive rolls paid for in debits.
- A roll should be up-and-out for a credit or a near-zero debit. If the fix needs a material debit, the answer is close-or-accept, not roll.
- Event walls override the budget: never roll into or past an earnings print.
- When a strike is threatened and the budget is spent: buy to close, or let the covering shares / LEAP do their job.
- Applies to covered calls, PMCC overwrites and short-put management alike, unless you narrow it.

**Why:** Chained defensive rolls are how a capped-premium trade quietly becomes an uncapped loss-chase - each roll pays a debit to postpone the same decision. One roll is repositioning; three is denial.

**Yours to set:** The budget itself (1, exceptionally 2) - confirm or SET YOUR OWN. Any name you never want assigned may carry a stricter per-name management rule - SET YOUR OWN.
