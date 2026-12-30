---
name: crash-gate-clears-by-aging-not-recovery
description: The FW-1.5 crash-speed gate measures the speed of a decline, not the price level, so it clears passively as the crash ages out of its lookback window even at a flat price — a pass is not evidence that anything improved.
type: parameter
kind: method-note
---

**Finding:** The FW-1.5 crash-speed gate looks at the decline over the trailing 20 sessions. Once a crash is older than that window the gate goes quiet, even if the name still sits far below where it started. Measured on crashed names held flat at spot: they cleared in roughly 10 to 16 sessions with no recovery at all, while clearing the same day would have needed rallies of roughly 8% to 36%. That gap is the point. This is correct behaviour for a speed gate, not a defect — but nothing in the verdict distinguishes "never crashed" from "crashed and the window rolled off"; both return the same result.

**How to apply:** Never read a passively cleared gate as a green light. When a recently crashed name starts passing, re-gate it on the merits, each independently:
- VRP against realized vol, not the IV level — a crashed name can show very high IV and still be selling below realized.
- Distance below the 50-day average — a name 20–25% under it has not turned.
- The IV-percentile floor.
- The event window — a print often lands right around when the gate clears.
- Whether you already hold it — the FW-1.5 carve-out for a covered call on stock already held applies only then; otherwise every structure is new capital.

A slower-decaying "recent drawdown" companion readout is an open idea, parked: no research supports a specific window, so none is authored.
