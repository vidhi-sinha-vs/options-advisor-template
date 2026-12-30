---
name: fw12-own-print-only
description: The FW-1.2 earnings-window gate is tested on the name's own earnings print only; peer earnings are not applied as a gate, though peer prints inside the expiry window may be named on the proposal as a readout line.
type: parameter
kind: rule-default
---

**Rule:**
- The FW-1.2 earnings window (own earnings or major product event within ~15 days) is tested on the name's OWN print only. The "peer earnings" words in the framework line are NOT applied as a gate - the engine's candidate filter works this way.
- The peer words stay in the framework text as written but do not bind. Editing the framework to say so is a strategy-surface change that needs your yes on the diff.
- Suggested practice (readout only - no gate, no size effect): every overwrite / cash-secured-put proposal names the cluster prints that fall inside the proposed expiry's life, e.g. "peer prints inside the window: <name> <date>". This is advisor practice until you adopt it as a rule.

**Why:** The evidence behind FW-1.2 is about a name's own event; "peer" carries no tested threshold and, applied strictly, would remove most expiries during earnings season for every clustered name. The cost is real - a peer print can move the name while a short is open - but it is already carried by other rules: the 1.5x loss line, the shield delta caps and lot sizing.

**Yours to set:** Whether to apply the peer reading as a gate after all - SET YOUR OWN. The cluster / peer map used for the readout line lives in `book-risk-params` and your earnings calendar - SET YOUR OWN.
