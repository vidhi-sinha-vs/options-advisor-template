---
name: csp-lens-params
description: MACHINE-READ cash-secured-put settings: the names you would accept owning, a per-name collateral cap and an IV ceiling. PLACEHOLDER that blocks every put until you set your own.
type: parameter
kind: params
---

# PLACEHOLDER, deliberately fail-closed: the parser needs all three keys, so these values are
# stand-ins that let nothing through. Replace all three with your own before any put is gated.
#   own_worthy      = tickers you would be content to own through assignment
#   cap_usd         = your per-name collateral cap in dollars. `starter/derive_caps.py --write`
#                     sets it to 20% of your account value (see csp-cap-structure)
#   iv_ceiling_pct  = IV level above which a put is not sold; 999 means no ceiling
own_worthy: SPY
cap_usd: 1
iv_ceiling_pct: 999
