---
name: bear-sleeve-policy
description: Bear sleeve: defined-risk positions only, total max loss at most 3% and single-position max loss at most 1% of the account, one taxable venue, and a yearly round-trip budget. No entry rules are evidence-backed; treat it as a capped behavioural expense, not an edge.
type: parameter
kind: rule-default
---

**Rule:**
- Defined risk ONLY. An uncovered short call is undefined risk and fails the cap check outright, whatever its size.
- Total bear-sleeve MAX LOSS <= 3% of the account; single bear position MAX LOSS <= 1% of the account. The cap is on max loss, not on notional.
- Turnover budget: 6 round trips per year, counted at the closing leg.
- Venue: a taxable account only, never a tax-advantaged one.
- What counts (FW-8.6): long puts, and short calls with no covering long. An overwrite against a held long is FW-5.5 management, not a bear position. A long put sitting UNDER a short put of the same symbol and expiry is an income-spread hedge and is excluded; a long put ABOVE a short put is a debit spread and counts.
- Entry rules are deliberately UNSET — structure, delta, days to expiry, entry trigger, take-off rule. Do not fill them in from other sleeves' defaults.
- Exclusions that may be stated as findings: no put ratios; no collars (that is FW-5.5 management); no far-out-of-the-money strikes; never invert the IV-percentile selling floors into a buying gate (FW-8.6a); no stop-loss on a defined-risk position; do not import the 50-60% capture band.
- Until the caps are set, the check reports only and returns no verdict.

**Why:** A book of short puts and long calls is long delta twice over, and overwriting is otherwise the only structure that pays in a falling tape. But the research (`research/2026-07-28-bear-sleeve-entry-rules.md`) found no evidence-backed entry rule and no demonstrated edge: with gross edge near zero the expected return is transaction cost, roughly 8% of capital at risk per round trip, so turnover is the decisive variable. In a taxable account a loss offsets short-term gains; in a tax-advantaged account it is permanently lost capital.

**Yours to set:** SET YOUR OWN venue (which taxable account), and confirm or change the 3% / 1% caps and the yearly round-trip budget — including whether you want a bear sleeve at all.
