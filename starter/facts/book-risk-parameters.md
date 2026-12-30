---
name: book-risk-parameters
description: Narrative companion to the machine-read book-risk-params fact (FW-8.x): per-cluster caps of 25% short-put assignment notional and 35% long-dated-call mark, a 1.5x loss-side review trigger, and a cluster map that is your judgment. Unset values report only.
type: parameter
kind: rule-default
---

**Rule:** This fact is the NARRATIVE one; nothing parses it. The binding values live in `book-risk-params` (pure key:value, read by `bookrisk.parse_book_risk_params`).
- Cluster caps (FW-8.4), two of them, mirroring the two sleeves: cluster short-put ASSIGNMENT NOTIONAL <= 25% of the account (`cluster_shortput_cap_pct: 25`), and cluster LEAP MARK <= 35% (`cluster_leap_cap_pct: 35`).
- A cluster cap only does work if it is TIGHTER than the matching total cap (40% total short-put collateral, 60% total LEAP sleeve).
- A breach warns and blocks ADDING to the cluster. It never forces an unwind.
- Loss-side trigger (FW-8.3): `loss_trigger_multiple: 1.5` — a short option marked at 1.5x the credit received triggers a WRITTEN REVIEW, not a forced action. It mirrors the 50-60% capture band on the winning side.
- Cluster map: correlation groupings are YOUR judgment, not the engine's. Unmapped names are reported visibly, never silently zeroed. Cluster by business line; where two clusters trade together on bad days, judge their combined exposure at gate time rather than treating the second cluster as free headroom.
- Any parameter that is unset makes its check REPORT-ONLY — never "passed". If the exposure basis and the cap basis do not match, the check is reported as UNAVAILABLE, never as a breach and never as a pass.
- Bear-sleeve caps live in the same machine-read fact; see `bear-sleeve-policy`.

**Why:** Per-name caps can all pass while one correlated cluster carries most of the book; a book-level view is what catches that (FRAMEWORK.md FW-8.3, FW-8.4). The cap values are owner parameters, not research outputs.

**Yours to set:** SET YOUR OWN cluster map (which of your names sit in which cluster) in `book-risk-params`. Confirm or change the 25% / 35% caps and the 1.5x trigger.

**Unclear in source:** whether the cluster caps are measured on the options account alone or household-wide was left open; the 25% / 35% values were calibrated to a single options account, so choose the basis before relying on the numbers.
