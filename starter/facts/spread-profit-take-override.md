---
name: spread-profit-take-override
description: Per-name override of the credit-spread profit target: 30-40% of credit on a named very-high-volatility underlying, while the house 50-60% band stays for every other spread. The cut point is the short strike being touched.
type: parameter
kind: rule-default
---

**Rule:**
- On a name you list here, a credit spread takes profit at 30-40% of the credit received. The override is scoped to the listed names ONLY.
- Every other spread keeps the house band in RISK-LEVELS.md (execution rule 2): 50-60% of credit. Do not propagate the lower target to the framework.
- Cut point, written before entry: the short strike is touched.
- Judge the override on risk, not on income per trade. A lower target realises less credit per trade, so the same income needs more round trips, and commissions plus the bid/ask take a larger share of each one.
- Option prices computed from a model rather than live quotes are estimates. Re-price on your platform before any order.

**Why:** On a very-high-volatility underlying, time in the trade is the risk: the 30-day expected move is large and the short leg's chance of finishing in the money is high even at a low delta. Closing earlier cuts the exposure window and the near-expiry gamma. It is a risk reduction, not a yield improvement.

**Yours to set:** SET YOUR OWN list of names that get the 30-40% target (an empty list means the house band applies everywhere). Which correlation cluster each name belongs to is yours as well and lives in `book-risk-params`.
