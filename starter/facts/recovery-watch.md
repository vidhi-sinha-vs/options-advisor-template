---
name: recovery-watch
description: MACHINE-READ roster of names that passed a fundamentals check and are being watched for a recovery entry. EMPTY until a name passes; failed or unscored names are never listed.
type: parameter
kind: registry
---

# Optional header:   iv_ceiling_pct: <number>      (your buy-ladder IV ceiling; no default)
# One name per line:
#   TICKER: verdict=pass|marginal, pass_date=YYYY-MM-DD, refresh_by=YYYY-MM-DD, source=<research-file-or-fact>, state=active|dormant
