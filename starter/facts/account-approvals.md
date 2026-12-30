---
name: account-approvals
description: MACHINE-READ options approval per account, so a covered call is only proposed where it can actually be written. EMPTY until you say which of your accounts can trade options.
type: parameter
kind: registry
---

# One account per line:   <account label>: yes|no|unknown
# Labels must be ones the store accepts (see reference/INGESTION.md), e.g. robinhood, tradestation, fidelity.
