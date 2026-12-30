---
name: daily-screener-checkin
description: The screener runs at your first advise or discover interaction each trading day — foreground and announced, never scheduled — followed by a held-longs momentum sweep; the first session of the week adds a risk-level check and due dated plans.
type: parameter
kind: convention
---

**Convention:** Each trading day, triggered by your first relevant interaction (not cron, not a background job):
1. If `scan_is_stale('store')` is true (no scan yet today), run the watch-universe scan in the foreground and announce it in one line.
2. Run the FW-5.5 momentum sweep on all held long positions.
3. Deliver the lenses (income, LEAP, CSP) plus the exclusions with their reasons.

Weekly layer, on the first session of the week: ask or confirm the week's risk level, and surface every dated plan that is due or standing.

**Why:** Running on your first interaction means the scan is fresh exactly when you are looking at it and nothing happens unattended; the weekly layer stops a risk setting or a dated plan from silently going stale.

**Yours to set:** First-interaction versus a scheduled run, which day carries the weekly layer, the size of your watch universe, and which lenses you want read out.
