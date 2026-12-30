---
name: overwrite-check-on-held-longs
description: Every advice interaction and weekly check-in scans held long-delta positions for momentum breaks (failed double top, distribution volume, close below the 20-day SMA) and, with IV percentile above ~50, proactively raises the overwrite / hedge question.
type: parameter
kind: rule-default
---

**Rule:**
- On every advice interaction and every weekly check-in, for each held long-delta position (LEAPs, shares), check:
  1. failed double top / lower high;
  2. the heaviest-volume day in the recent run being a down / fade day (distribution);
  3. a close below the 20-day SMA.
- IF any fire AND the name's IV is elevated (IV percentile > ~50): raise the overwrite question explicitly - suggest a concrete short call (strike / expiry / premium) against the position, state the cushion size and the cap risk, and respect the earnings-window rule (do not overwrite straight through a print unless you opt in).
- You still decide. The duty is that the question gets ASKED.
- Checks 2 and 3 are coded in the engine's held-long momentum check (FW-5.5 / FW-5.6). Check 1 is deliberately left as a judgment call (not coded), so it is looked at by hand.
- A preference against reflexively capping winners does NOT mean staying silent when the chart breaks.

**Why:** A long position can sit unhedged through a visible topping / distribution window right before a sharp drop simply because nobody raised the question. Elevated IV at that moment is also when a short call pays most for the protection it gives.

**Yours to set:** The list of held long-delta positions comes from your own positions store - SET YOUR OWN by loading your data. The check-in cadence (weekly) and the IV-percentile trigger (~50) - confirm or SET YOUR OWN.

**Unclear in source:** whether the daily scan now runs this sweep over every held position automatically or it still has to be assembled by hand - treat it as a duty to verify each readout.
