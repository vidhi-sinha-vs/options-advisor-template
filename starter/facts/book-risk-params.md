---
name: book-risk-params
description: MACHINE-READ book-level risk parameters: cluster caps as percentages, the loss-line multiple and the bearish-sleeve limits. Starter defaults; the cluster map is yours to write.
type: parameter
kind: params
---

# Pure key: value. '#' lines are comments.
# Cluster map — names that tend to fall together, so one sector rout cannot hit every position at once.
# None shipped: add one line per cluster, e.g.   cluster_ai_semis: NVDA, AMD, AVGO
cluster_shortput_cap_pct: 25
cluster_leap_cap_pct: 35
loss_trigger_multiple: 1.5
bear_total_max_loss_pct: 3
bear_single_max_loss_pct: 1
bear_defined_risk_only: true
bear_max_round_trips_per_year: 6
# bear_venue: <the account label you would use for bearish defined-risk trades>
