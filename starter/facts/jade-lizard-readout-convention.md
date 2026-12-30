---
name: jade-lizard-readout-convention
description: A jade lizard is read out only on request, as a composition of two already-gated structures — a cash-secured put plus a call vertical on the same expiry — with estimated credits, credit-versus-width arithmetic, each leg gated on its own, and never called riskless.
type: parameter
kind: convention
---

**Convention:** When you ask for a jade lizard on a named ticker, the advisor composes it from the two structures the framework already gates — it never invents a third. The scan does not compute it and there is no daily block.
- Put leg: the CSP-lens put (or a short put you already hold), under the FW-1.2 event gate, FW-1.5 crash-speed gate, FW-1.6 wheelable test, your CSP collateral caps and your assignment ruling for that account.
- Call leg: a spread-lens call vertical on the same expiry, under the spread-lens constants and your per-trade, weekly and open-count spread caps, plus the FW-1.5 posture for a new short call. In an uptrend that posture allows only a low-delta shield call, which usually prices the vertical near zero — the readout says so.
- Readout: both credits stated as model estimates when the data plan has no bid/ask, the width, put-plus-call credit versus width, both legs' gate results with caps stacked, and the plain statement that the structure is never riskless — the credit floor does not remove the tail (RESEARCH.md §4s).

**Why:** Composing from gated parts keeps every existing limit in force, and stating estimates and the tail openly stops a no-upside-risk structure from being mistaken for a no-risk one.

**Yours to set:** Whether you use this structure at all, on-request versus a regular block, and the spread caps and delta the call leg is fitted to.
