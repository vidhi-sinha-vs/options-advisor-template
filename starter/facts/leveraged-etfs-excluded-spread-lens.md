---
name: leveraged-etfs-excluded-spread-lens
description: Leveraged (2x/3x) and inverse ETFs are excluded from the spread lens (FW-7.16), from the watch universe and from any short-premium or condor structure in any account. Bearish defined-risk views go in the bear sleeve on 1x index ETFs.
type: parameter
kind: rule-default
---

**Rule:**
- Leveraged (2x / 3x) and inverse ETFs are excluded from:
  - the FW-7.16 spread-lens universe (`spread-lens-params` `index_etfs` stays 1x broad-index products);
  - the watch universe (do not propose adding them);
  - any short-premium or condor structure in any account.
- Do not re-propose them.
- A bearish defined-risk view is expressed through the bear sleeve (`bear-sleeve-policy`) with debit spreads on 1x index ETFs, never with options on inverse funds.
- NOT excluded: cash-settled index options (SPX / XSP class — no early assignment). They are usable only if your market-data plan carries an indices feed.

**Why:**
1. No evidence — every surviving figure in RESEARCH.md §4s is on 1x index products; constants for 3x products would be guessed.
2. Mechanics — a 3x product touches a short strike about three times as often, and daily-reset decay adds path dependence the option math does not see.
3. A spread on an inverse fund is a directional index bet under another ticker, invisible to the cluster caps; a leveraged sector fund stacks a cluster from outside the cluster map.
4. Their IV runs above the 60% richness line (an FW-7.4 red flag), and the FW-1.5 decline-speed gate would fire repeatedly.

**Yours to set:** SET YOUR OWN 1x index ETF list in `spread-lens-params`. Otherwise nothing — confirm or change the exclusion above.
