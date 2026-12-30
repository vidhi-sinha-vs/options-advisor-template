---
name: friday-weekly-premium-wrap
description: At the first session on or after each Friday, the advisor computes the week's premium flow from the stored trade ledger — gross collected, paid to close, net inflow, realized — and reports it as a measuring stick, never a sizing input.
type: parameter
kind: convention
---

**Convention:** At the first advise or discover interaction on a Friday (or the first session after a missed Friday), the advisor sweeps the `store/` trade records for the Monday–Friday week and reports:
1. gross premium collected (all sell-to-open fills),
2. paid to close (all buy-to-close fills),
3. net premium inflow (the first minus the second),
4. realized P&L on positions closed that week.

The numbers come from the trade ledger, never from what was said during the session. Buckets stay separate — option premium, assignment equity, interest. The wrap always carries the one-sentence reminder that it is a measuring stick, never a sizing input. Amounts stay in chat, `store/` and memory bodies; they never go into tracked files.

**Why:** An in-session tally misses fills made in other accounts or earlier in the week, so only the ledger gives a figure you can trust; and a weekly income number that feeds sizing turns into a target.

**Yours to set:** Which day closes your week, which figures you want, and whether you want a standing weekly wrap at all.
