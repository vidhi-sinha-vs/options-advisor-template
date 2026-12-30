---
name: spread-lens-params
description: MACHINE-READ settings for the index-ETF spread lens: which index ETFs it covers and the per-trade maximum loss. The index list is a research default; the loss caps are PLACEHOLDERS that block every spread until starter/derive_caps.py sizes them from your account.
type: parameter
kind: params
---

# Pure key: value. '#' lines are comments.
# index_etfs: from reference/RESEARCH.md §4s (the evidence is index-based).
# max_loss_usd / max_loss_usd_single_name: PLACEHOLDERS, deliberately fail-closed. The parser needs
#   a positive number, so 1 stands in and lets nothing through. `starter/derive_caps.py --write` sets
#   both to your Level-3 per-trade cap, sized from your account value ("Your dollar caps" in
#   reference/RISK-LEVELS.md); change either by hand if you want a different figure.
index_etfs: SPY, QQQ, IWM
max_loss_usd: 1
max_loss_usd_single_name: 1
