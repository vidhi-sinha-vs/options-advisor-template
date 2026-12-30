---
name: income-bias-and-vrp-catch22
description: Lessons on reject-lean and the earnings/VRP catch-22: a fair-value put pays only the risk-free rate, scan VRP is inflated by prints in its sampling window, nudging the VRP threshold is gate-weakening, and the event-vol door stays shut.
type: parameter
kind: method-note
---

**Finding:**
- A zero-EV cash-secured put is a T-bill with assignment risk attached: the collateral earns the risk-free rate and a fair-value premium adds nothing to it.
- The catch-22 — VRP looks positive only around earnings, where the FW-1.2 event gate blocks — is largely a measurement effect. On one measured strike ladder the print was worth about +2 vol points. Scan ATM IV is sampled 25–50 days out, a window that contains a quarterly print roughly 30–55% of the time, so much "positive VRP outside earnings" is the same artifact.
- Adding two or three points to the VRP threshold is wrong either way: as a threshold it passes fair-value trades, which is gate-weakening; as an error bar it makes a small positive VRP indistinguishable from zero.
- RESEARCH.md §4m: pre-earnings IV is well calibrated and unconditional single-name straddle selling is not profitable net of costs, so the event gate forfeits close to nothing and the `event_vol_sale` bypass stays shut absent new evidence.
- The VRP floor is a weakened house heuristic, not a hard gate; and a lens's writable count can be a household total rather than one executable order.

**How to apply:** Present a fair-value put as "pays about the risk-free rate and carries this assignment probability", not as a bare gate verdict. Price the traded expiry, not the scan sample. Lead the readout with the lens that serves your stated objective — for income, overwrites on stock already owned — rather than with a run of rejects, and report writable capacity per account. Before rejecting a wheelable name on VRP grounds, ask intent: the acquisition lane compares put premium with a limit order and T-bill carry, gated by the event gate, crash gate and caps, not by the VRP floor. When gates bind, the working lanes are pre-print expiries, post-print re-gates on the plain ruler, and rotation into cheap vol.
