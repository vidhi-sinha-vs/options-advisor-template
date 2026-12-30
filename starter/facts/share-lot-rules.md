---
name: share-lot-rules
description: Share-lot rules: any name you start buying as shares is a campaign toward a full round lot, reached over time in tranches, and the cash reserve never drops under a per-account floor in accounts that run options. Read by leg six of the Share-Path Checklist.
type: parameter
kind: rule-default
---

**Rule:**
- TARGET LOT: any name you start buying as shares is a campaign toward a full ROUND LOT (100 shares, the unit one covered call covers) — `target_shares_per_name = 100` minimum.
- The target is a DESTINATION, reached over time in tranches at the right prices. A name whose research is done and whose first tranche is bought is a live CAMPAIGN until it reaches the lot. Funding may come from present cash or from future sources you choose; the advisor never proposes a sale to fund a campaign unless asked.
- CASH FLOOR: the cash reserve never drops under your floor at any tranche (`cash_floor_usd`). The floor is PER ACCOUNT — the account funding the tranche.
- The floor exists for accounts that run options (collateral and assignment cash). An account with NO options approval carries a floor of zero; its whole cash line may be deployed into shares.
- Lots of the same name in different accounts count toward the same campaign unless you rule otherwise.
- Every tranche still runs the Share-Path Checklist in RISK-LEVELS.md. Each run states shares held versus the target and cash after the tranche versus that account's floor. The next tranche's price is written as a `price-levels` line so the sweep prompts you; it is never left as a manual note.

**Why:** A round lot is the unit that can later carry a covered call, and treating it as a destination stops high-priced names from being excluded by today's cash. The floor keeps collateral and assignment cash available in the accounts that need it.

**Yours to set:** SET YOUR OWN `cash_floor_usd` (the source figure was sized to another account), which accounts carry it, and which names are live campaigns. Confirm or change the 100-share target.
